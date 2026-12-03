import re
from io import BytesIO
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import statsmodels.api as sm
from statsmodels.stats.stattools import durbin_watson
import streamlit as st


NIVEL_SIGNIFICANCIA = 0.05

ARCHIVO_CSV = "datos_traspaso_cambiario.csv"
RUTA_CSV_POR_DEFECTO = Path(__file__).resolve().parent / ARCHIVO_CSV

COL_X = "var_tc_fix"
COL_Y = "inflacion_mensual"

NOMBRE_X = "Variación mensual del tipo de cambio FIX (%)"
NOMBRE_Y = "Inflación mensual del INPC (%)"

TITULO_APP = "Traspaso cambiario en México: Tipo de cambio FIX e inflación (2023–2026)"
TITULO_GRAFICA_DISPERSION = (
    "Variación del tipo de cambio FIX e inflación mensual en México, 2023-2026"
)
TITULO_GRAFICA_RESIDUOS = "Residuos de la regresión MCO"
ETIQUETA_EJE_X_RESIDUOS = "Inflación mensual estimada (%)"
ETIQUETA_EJE_Y_RESIDUOS = "Residuo (puntos porcentuales)"
NOMBRE_PREDICCION = "Predicción MCO (%)"
NOMBRE_RESIDUO = "Residuo (puntos porcentuales)"

plt.rcParams.update(
    {
        "font.family": "DejaVu Sans",
        "font.size": 10,
        "axes.titlesize": 12,
        "axes.titleweight": "bold",
        "axes.labelsize": 10.5,
        "xtick.labelsize": 9,
        "ytick.labelsize": 9,
        "figure.facecolor": "white",
        "axes.facecolor": "white",
        "savefig.facecolor": "white",
        "axes.edgecolor": "#8C8C8C",
    }
)


def _csv_bytes(df: pd.DataFrame) -> bytes:
    """Convierte una tabla en CSV UTF-8 con BOM para que Excel lea los acentos."""
    return df.to_csv(index=False).encode("utf-8-sig")


def _excel_bytes(hojas: dict[str, pd.DataFrame]) -> bytes:
    """Crea un archivo Excel en memoria con una hoja por cada tabla."""
    buffer = BytesIO()
    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        for nombre_hoja, tabla in hojas.items():
            tabla.to_excel(writer, sheet_name=nombre_hoja, index=False)
    return buffer.getvalue()


def _png_bytes(fig) -> bytes:
    """Guarda una figura de matplotlib como PNG de alta resolución en memoria."""
    buffer = BytesIO()
    fig.savefig(
        buffer,
        format="png",
        dpi=300,
        bbox_inches="tight",
        facecolor="white",
    )
    return buffer.getvalue()


def _r2_texto(r_squared: float) -> str:
    """Presenta el R² y explica el caso en que no está definido."""
    if np.isnan(r_squared):
        return "No definido (Y constante)"
    return f"{r_squared:.6f}"


def _formato_estadistico(valor: float) -> str:
    """Muestra un estadístico con seis decimales o indica si no es calculable."""
    if not np.isfinite(valor):
        return "No calculable"
    return f"{valor:.6f}"


def _formato_p(valor_p: float) -> str:
    """Muestra el valor p sin convertirlo visualmente en un cero exacto."""
    if not np.isfinite(valor_p):
        return "No calculable"
    if valor_p < 1e-6:
        return f"{valor_p:.3e}" if valor_p > 0 else "< 1e-300"
    return f"{valor_p:.6f}"


def _significancia_texto(valor_p: float) -> str:
    """Resume la decisión al nivel de significancia definido."""
    if not np.isfinite(valor_p):
        return "No calculable"
    return "Sí" if valor_p < NIVEL_SIGNIFICANCIA else "No"


def _detectar_columna_periodo(df: pd.DataFrame, col_x, col_y):
    """Busca una columna de periodo o fecha para conservarla en las descargas."""
    palabras_clave = {
        "periodo",
        "period",
        "fecha",
        "date",
        "time",
        "tiempo",
        "mes",
        "month",
        "trimestre",
        "quarter",
        "año",
        "anio",
        "year",
        "semana",
        "week",
        "día",
        "dia",
        "day",
    }

    # Cualquier columna con tipo fecha se conserva aunque su nombre no sea obvio.
    for columna in df.columns:
        if columna not in (col_x, col_y) and pd.api.types.is_datetime64_any_dtype(df[columna]):
            return columna

    for columna in df.columns:
        if columna in (col_x, col_y):
            continue
        partes = re.split(r"[^0-9a-záéíóúüñ]+", str(columna).strip().lower())
        if any(parte in palabras_clave for parte in partes if parte):
            return columna

    return None


def _leer_csv(fuente) -> pd.DataFrame:
    """Lee un CSV en UTF-8 (con BOM) y reintenta en Latin-1 si hace falta."""
    try:
        return pd.read_csv(fuente, encoding="utf-8-sig")
    except UnicodeDecodeError:
        if hasattr(fuente, "seek"):
            fuente.seek(0)
        return pd.read_csv(fuente, encoding="latin-1")


def _estilizar_ejes(ax) -> None:
    """Aplica un estilo limpio y uniforme a los ejes de las gráficas."""
    ax.grid(True, color="#D9D9D9", linestyle="--", linewidth=0.7, alpha=0.55)
    ax.set_axisbelow(True)
    for lado in ("top", "right"):
        ax.spines[lado].set_visible(False)
    for lado in ("left", "bottom"):
        ax.spines[lado].set_color("#8C8C8C")
    ax.tick_params(colors="#333333")


def _reporte_texto(
    fuente_datos: str,
    nombre_x: str,
    nombre_y: str,
    n_filas: int,
    beta_0: float,
    beta_1: float,
    r_squared: float,
    mse: float,
    inter_np: float,
    pend_np: float,
    coincide_polyfit: bool,
    errores_estandar: np.ndarray,
    t_estadisticos: np.ndarray,
    p_valores: np.ndarray,
    dw: float,
) -> str:
    """Construye un reporte legible con los resultados del ajuste MCO."""
    lineas = [
        "Reporte de la regresión por Mínimos Cuadrados Ordinarios (MCO)",
        "Estudio: Traspaso cambiario en México (2023–2026)",
        "=" * 66,
        f"Fuente de datos: {fuente_datos}",
        f"Variable independiente (X): {nombre_x}",
        f"Variable dependiente (Y): {nombre_y}",
        f"Filas usadas: {n_filas}",
        "",
        "Ecuación estimada:",
        f"Y = {beta_0:.6f} + {beta_1:.6f} * X",
        "",
        "Métricas del modelo:",
        f"  Intercepto (β₀): {beta_0:.6f}",
        f"  Pendiente (β₁): {beta_1:.6f}",
        f"  R²: {_r2_texto(r_squared)}",
        f"  MSE: {mse:.6f}",
        f"  Durbin-Watson: {_formato_estadistico(dw)}",
        "",
        "Significancia estadística (prueba t bilateral):",
        f"  Nivel de significancia: {NIVEL_SIGNIFICANCIA:.2f} (5 %)",
        f"  Grados de libertad: n - 2 = {n_filas - 2}",
        (
            f"  β₀ (intercepto): error estándar={_formato_estadistico(errores_estandar[0])} | "
            f"t={_formato_estadistico(t_estadisticos[0])} | "
            f"p={_formato_p(p_valores[0])} | "
            f"significativo={_significancia_texto(p_valores[0])}"
        ),
        (
            f"  β₁ (pendiente): error estándar={_formato_estadistico(errores_estandar[1])} | "
            f"t={_formato_estadistico(t_estadisticos[1])} | "
            f"p={_formato_p(p_valores[1])} | "
            f"significativo={_significancia_texto(p_valores[1])}"
        ),
        "  Un valor p menor que 0.05 indica evidencia estadística contra β = 0;",
        "  no demuestra causalidad ni sustituye el análisis económico.",
        "",
        "Interpretación:",
        (
            f"  Por cada punto porcentual que aumenta {nombre_x}, {nombre_y} cambia "
            f"en promedio {beta_1:.6f} puntos porcentuales."
        ),
        "  X e Y están expresadas en porcentaje mensual; β₁ se interpreta en puntos porcentuales.",
        "",
        "Durbin-Watson:",
        "  Valores cercanos a 2 no sugieren autocorrelación de primer orden.",
        "  Solo detecta ese tipo de autocorrelación y no es una prueba definitiva;",
        "  los valores críticos dependen del número de observaciones y regresores.",
        "",
        "Verificación contra np.polyfit:",
        (
            f"  Intercepto MCO: {beta_0:.6f} | np.polyfit: {inter_np:.6f} | "
            f"Diferencia: {abs(beta_0 - inter_np):.6e}"
        ),
        (
            f"  Pendiente MCO: {beta_1:.6f} | np.polyfit: {pend_np:.6f} | "
            f"Diferencia: {abs(beta_1 - pend_np):.6e}"
        ),
        f"  Resultado: {'Coinciden' if coincide_polyfit else 'No coinciden'}",
        "",
        "Generado con la aplicación de traspaso cambiario en Streamlit.",
    ]
    return "\n".join(lineas)


st.set_page_config(
    page_title="Traspaso cambiario en México",
    page_icon="📈",
    layout="centered",
)

st.title(TITULO_APP)
st.markdown(
    "Estimación de una regresión lineal simple por **Mínimos Cuadrados Ordinarios (MCO)** "
    "del traspaso del tipo de cambio FIX a la inflación mensual del INPC. "
    "Los coeficientes se calculan con álgebra matricial y la inferencia con `statsmodels`."
)


st.sidebar.header("Datos del estudio")
archivo_subido = st.sidebar.file_uploader(
    "Sube un archivo CSV (opcional)",
    type=["csv"],
    key="archivo_csv",
    help=(
        "Si no subes un archivo, se usa datos_traspaso_cambiario.csv de la carpeta "
        "del proyecto. El CSV debe incluir las columnas var_tc_fix e inflacion_mensual."
    ),
)
st.sidebar.markdown("**Variables del modelo**")
st.sidebar.caption(f"X: {NOMBRE_X}")
st.sidebar.caption(f"Y: {NOMBRE_Y}")
st.sidebar.caption(
    "La app usa las variaciones mensuales ya calculadas; no las vuelve a calcular."
)

if archivo_subido is not None:
    try:
        df = _leer_csv(archivo_subido)
        fuente_datos = f"{archivo_subido.name} (archivo cargado)"
    except Exception as exc:
        st.error(
            "No se pudo leer el archivo CSV. Verifica que sea un archivo CSV válido "
            "y que use comas como separador."
        )
        st.caption(f"Detalle técnico: {exc}")
        st.stop()
elif RUTA_CSV_POR_DEFECTO.is_file():
    try:
        df = _leer_csv(RUTA_CSV_POR_DEFECTO)
        fuente_datos = f"{ARCHIVO_CSV} (archivo del proyecto)"
    except Exception as exc:
        st.error(
            "No se pudo leer el archivo de datos del proyecto. Verifica que no esté "
            "corrupto y que use comas como separador."
        )
        st.caption(f"Detalle técnico: {exc}")
        st.stop()
else:
    st.error(
        f"No se encontró el archivo «{ARCHIVO_CSV}» en la carpeta del proyecto. "
        "Súbelo desde la barra lateral para continuar."
    )
    st.info(
        f"Coloca «{ARCHIVO_CSV}» junto a app.py o cárgalo con el selector de archivos. "
        "El CSV debe incluir las columnas var_tc_fix e inflacion_mensual."
    )
    st.stop()


columnas_faltantes = [col for col in (COL_X, COL_Y) if col not in df.columns]
if columnas_faltantes:
    st.error(
        "Faltan columnas requeridas en el CSV: "
        + ", ".join(f"«{col}»" for col in columnas_faltantes)
        + "."
    )
    st.caption(
        "Columnas encontradas: "
        + ", ".join(f"«{col}»" for col in map(str, df.columns))
        + "."
    )
    st.stop()


col_periodo = "fecha" if "fecha" in df.columns else _detectar_columna_periodo(df, COL_X, COL_Y)
columnas_datos = ([col_periodo] if col_periodo is not None else []) + [COL_X, COL_Y]

datos = df[columnas_datos].copy()
datos[COL_X] = pd.to_numeric(datos[COL_X], errors="coerce")
datos[COL_Y] = pd.to_numeric(datos[COL_Y], errors="coerce")
datos = datos.replace([np.inf, -np.inf], np.nan)

filas_originales = len(datos)
datos = datos.dropna(subset=[COL_X, COL_Y])
filas_omitidas = filas_originales - len(datos)
if filas_omitidas > 0:
    st.warning(
        f"Se omitieron {filas_omitidas} fila(s) sin valores numéricos válidos en "
        f"{COL_X} o {COL_Y}."
    )

if len(datos) < 3:
    st.error("Se necesitan al menos 3 observaciones válidas para estimar la regresión.")
    st.caption(f"Observaciones válidas: {len(datos)}.")
    st.stop()

periodo_rango = None
if col_periodo is not None:
    valores_periodo = datos[col_periodo].dropna()
    if not valores_periodo.empty:
        try:
            periodo_rango = f"{valores_periodo.min()} a {valores_periodo.max()}"
        except TypeError:
            periodo_rango = None

if periodo_rango is not None:
    st.caption(
        f"Muestra: {len(datos)} observaciones mensuales · Periodo: {periodo_rango}."
    )
else:
    st.caption(f"Muestra: {len(datos)} observaciones mensuales.")

st.sidebar.markdown("---")
st.sidebar.caption(f"Fuente: {fuente_datos}")
st.sidebar.caption(f"Observaciones usadas: {len(datos)}")
if periodo_rango is not None:
    st.sidebar.caption(f"Periodo: {periodo_rango}")
st.sidebar.caption("Coeficientes: álgebra matricial · Inferencia: statsmodels")


st.subheader("1. Vista previa de los datos")
datos_vista = datos.rename(columns={COL_X: NOMBRE_X, COL_Y: NOMBRE_Y})
st.dataframe(datos_vista)
st.caption(f"Datos usados: {len(datos)} filas")
st.caption(
    f"Columnas del CSV usadas: `{COL_X}` (X) e `{COL_Y}` (Y). "
    "Se usan tal como vienen; no se recalculan variaciones porcentuales."
)
if col_periodo is not None:
    st.caption(
        f"Columna de periodo/fecha conservada en las descargas: **{col_periodo}**"
    )

X_data = datos[COL_X].to_numpy(dtype=float)
Y_data = datos[COL_Y].to_numpy(dtype=float)


X_matrix = np.column_stack([np.ones(len(X_data)), X_data])  # columna de unos + X
Y_matrix = Y_data.reshape(-1, 1)

XT_X = X_matrix.T @ X_matrix
if np.isclose(np.linalg.det(XT_X), 0):
    st.error("No se puede calcular: XᵀX no tiene inversa (¿todos los valores de X son iguales?).")
    st.stop()

beta = np.linalg.inv(XT_X) @ X_matrix.T @ Y_matrix
beta_0 = beta[0, 0]
beta_1 = beta[1, 0]


Y_pred = (X_matrix @ beta).flatten()
residuos = Y_data - Y_pred
ss_total = np.sum((Y_data - Y_data.mean()) ** 2)
ss_residual = np.sum(residuos ** 2)
r_squared = 1 - ss_residual / ss_total if ss_total != 0 else float("nan")
mse = ss_residual / len(Y_data)

# La inferencia requiere n - 2 grados de libertad en una regresión simple con intercepto.
grados_libertad = len(Y_data) - 2
tolerancia_ajuste_perfecto = np.finfo(float).eps * max(1.0, float(ss_total)) * 100
ajuste_perfecto = bool(ss_residual <= tolerancia_ajuste_perfecto)

if ajuste_perfecto:
    # Si los residuos son cero, los errores estándar y los valores p no están definidos.
    errores_estandar = np.array([np.nan, np.nan])
    t_estadisticos = np.array([np.nan, np.nan])
    p_valores = np.array([np.nan, np.nan])
    dw = float("nan")
    coincide_statsmodels = True
else:
    # statsmodels complementa la inferencia; los coeficientes siguen siendo los del cálculo matricial.
    modelo_ols = sm.OLS(Y_data, X_matrix).fit()
    errores_estandar = np.asarray(modelo_ols.bse, dtype=float)
    t_estadisticos = np.asarray(modelo_ols.tvalues, dtype=float)
    p_valores = np.asarray(modelo_ols.pvalues, dtype=float)
    dw = float(durbin_watson(residuos))
    coincide_statsmodels = bool(
        np.allclose(modelo_ols.params, beta.flatten(), rtol=1e-7, atol=1e-9)
    )

ajuste_casi_perfecto = (
    not ajuste_perfecto
    and np.isfinite(r_squared)
    and r_squared >= 1 - 1e-8
)

st.subheader("2. Resultados del modelo MCO")
c1, c2, c3 = st.columns(3)
c1.metric("Intercepto (β₀)", f"{beta_0:.4f}")
c2.metric("Pendiente (β₁)", f"{beta_1:.4f}")
c3.metric("R²", f"{r_squared:.4f}")
st.latex(rf"\hat{{Y}} = {beta_0:.4f} + {beta_1:.4f}\,X")
st.write(f"Error cuadrático medio (MSE): **{mse:.4f}**")
st.info(
    f"Traspaso estimado: por cada punto porcentual de aumento en la "
    f"**{NOMBRE_X}**, la **{NOMBRE_Y}** cambia en promedio "
    f"**{beta_1:.4f} puntos porcentuales**. Es una asociación lineal, no una relación causal."
)
st.caption(
    "X e Y están expresadas en porcentaje mensual; β₁ se interpreta en puntos porcentuales."
)

st.markdown("#### Significancia estadística de los coeficientes")
tabla_inferencia = pd.DataFrame(
    {
        "Parámetro": ["β₀ (intercepto)", "β₁ (pendiente)"],
        "Coeficiente estimado": [f"{beta_0:.6f}", f"{beta_1:.6f}"],
        "Error estándar": [
            _formato_estadistico(errores_estandar[0]),
            _formato_estadistico(errores_estandar[1]),
        ],
        "Estadístico t": [
            _formato_estadistico(t_estadisticos[0]),
            _formato_estadistico(t_estadisticos[1]),
        ],
        "Valor p bilateral": [
            _formato_p(p_valores[0]),
            _formato_p(p_valores[1]),
        ],
        "Significativo al 5 %": [
            _significancia_texto(p_valores[0]),
            _significancia_texto(p_valores[1]),
        ],
    }
)
st.table(tabla_inferencia)
st.caption(
    f"β₁ es la pendiente asociada a **{NOMBRE_X}**; β₀ es el intercepto "
    f"(valor de **{NOMBRE_Y}** cuando X = 0)."
)
st.caption(
    "Sí = p < 0.05; No = p ≥ 0.05. Los errores estándar, estadísticos t y valores p "
    "se calcularon con statsmodels (OLS) usando la misma matriz X, bajo los supuestos "
    "convencionales de MCO. "
    f"Grados de libertad: n - 2 = {grados_libertad}."
)
st.markdown(
    "El **valor p bilateral** indica qué tan probable sería observar un estadístico t "
    "al menos tan extremo si el coeficiente poblacional fuera cero. Si p < 0.05, "
    "se rechaza esa hipótesis nula al 5 %; si p ≥ 0.05, no hay evidencia suficiente "
    "para rechazarla. Un valor p pequeño **no demuestra causalidad** y un valor p "
    "grande no demuestra que el efecto sea exactamente cero."
)

if ajuste_perfecto:
    st.warning(
        "El ajuste es perfecto (residuos prácticamente cero). En este caso los errores "
        "estándar, los estadísticos t, los valores p y Durbin-Watson no están bien definidos."
    )
elif ajuste_casi_perfecto:
    st.warning(
        "El ajuste es casi perfecto. Los errores estándar y los valores p pueden ser "
        "inestables; interpreta la significancia con cautela."
    )

if not coincide_statsmodels:
    st.warning(
        "Los coeficientes de statsmodels no coinciden exactamente con el cálculo matricial. "
        "Revisa los datos antes de usar los valores p."
    )

st.markdown("#### Durbin-Watson")
st.metric("Estadístico Durbin-Watson", _formato_estadistico(dw))
st.caption(
    "Un valor cercano a 2 no sugiere autocorrelación de primer orden; por debajo de 2 "
    "puede indicar autocorrelación positiva y por encima de 2, negativa. Es solo un "
    "indicio: no es una prueba definitiva, solo detecta autocorrelación lineal de primer "
    "orden y sus valores críticos dependen del número de observaciones y de regresores. "
    "Si se aleja de 2, los errores estándar y valores p convencionales deben interpretarse "
    "con cautela."
)


st.subheader("3. Verificación contra una biblioteca")
pend_np, inter_np = np.polyfit(X_data, Y_data, 1)
verif = pd.DataFrame(
    {
        "Parámetro": ["Intercepto", "Pendiente"],
        "Nuestro MCO": [beta_0, beta_1],
        "np.polyfit": [inter_np, pend_np],
    }
)
verif["Diferencia"] = (verif["Nuestro MCO"] - verif["np.polyfit"]).abs()
st.table(verif)
coincide_polyfit = bool(np.allclose([beta_0, beta_1], [inter_np, pend_np]))
if coincide_polyfit:
    st.success("Los resultados coinciden con np.polyfit.")
else:
    st.warning("Los resultados difieren de np.polyfit; revisa los datos.")


st.subheader("4. Gráfica 1: dispersión y recta MCO")
orden = np.argsort(X_data)
fig, ax = plt.subplots(figsize=(8.2, 5.0), dpi=120)
ax.scatter(
    X_data,
    Y_data,
    s=35,
    color="#1F4E79",
    alpha=0.85,
    edgecolor="white",
    linewidth=0.6,
    label="Observaciones",
    zorder=2,
)
ax.plot(
    X_data[orden],
    Y_pred[orden],
    color="#C00000",
    linewidth=2.0,
    label=f"Recta MCO: Y = {beta_0:.4f} + {beta_1:.4f}X",
    zorder=3,
)
ax.set_title(TITULO_GRAFICA_DISPERSION, pad=12)
ax.set_xlabel(NOMBRE_X)
ax.set_ylabel(NOMBRE_Y)
ax.legend(frameon=False, fontsize=9, loc="best")
_estilizar_ejes(ax)
fig.tight_layout()
dispersion_png = _png_bytes(fig)
st.pyplot(fig)
st.download_button(
    "Descargar gráfica de dispersión (PNG, 300 dpi)",
    data=dispersion_png,
    file_name="dispersion_traspaso_cambiario.png",
    mime="image/png",
    key="descargar_dispersion_png",
)
st.caption(
    "Cada punto representa un mes de la muestra. La recta resume la relación lineal "
    "estimada por MCO. El PNG se genera a 300 dpi con fondo blanco."
)
plt.close(fig)

st.subheader("5. Gráfica 2: residuos de la regresión")
fig2, ax2 = plt.subplots(figsize=(8.2, 4.2), dpi=120)
ax2.scatter(
    Y_pred,
    residuos,
    s=30,
    color="#6A3D9A",
    alpha=0.8,
    edgecolor="white",
    linewidth=0.5,
    zorder=2,
)
ax2.axhline(0, color="#404040", linewidth=1.0, zorder=1)
ax2.set_title(TITULO_GRAFICA_RESIDUOS, pad=12)
ax2.set_xlabel(ETIQUETA_EJE_X_RESIDUOS)
ax2.set_ylabel(ETIQUETA_EJE_Y_RESIDUOS)
_estilizar_ejes(ax2)
fig2.tight_layout()
residuos_png = _png_bytes(fig2)
st.pyplot(fig2)
st.download_button(
    "Descargar gráfica de residuos (PNG, 300 dpi)",
    data=residuos_png,
    file_name="residuos_traspaso_cambiario.png",
    mime="image/png",
    key="descargar_residuos_png",
)
st.caption(
    "Si los residuos se ven al azar alrededor de 0, una recta es un buen modelo. "
    "Si forman una curva, la relación probablemente no es lineal. El PNG se genera "
    "a 300 dpi con fondo blanco."
)
plt.close(fig2)


st.subheader("6. Descargar resultados")
st.caption(
    "Descarga el resumen estadístico, los datos usados, un Excel con varias hojas "
    "o el reporte. Las gráficas en PNG de 300 dpi se descargan debajo de cada una."
)
if col_periodo is not None:
    st.caption(
        f"La columna de periodo/fecha **{col_periodo}** se incluye en el CSV de datos "
        "y en el Excel."
    )

resumen = pd.DataFrame(
    {
        "Métrica": [
            "Fuente de datos",
            "Variable independiente (X)",
            "Variable dependiente (Y)",
            "Columna de periodo/fecha",
            "Número de observaciones",
            "Intercepto (β₀)",
            "Pendiente (β₁)",
            "R²",
            "MSE",
            "Error estándar β₀",
            "Error estándar β₁",
            "Estadístico t β₀",
            "Estadístico t β₁",
            "Valor p β₀ (bilateral)",
            "Valor p β₁ (bilateral)",
            "Significativo al 5 % β₀",
            "Significativo al 5 % β₁",
            "Nivel de significancia",
            "Durbin-Watson",
            "Verificación con np.polyfit",
        ],
        "Valor": [
            fuente_datos,
            NOMBRE_X,
            NOMBRE_Y,
            str(col_periodo) if col_periodo is not None else "No incluida",
            len(datos),
            beta_0,
            beta_1,
            _r2_texto(r_squared),
            mse,
            _formato_estadistico(errores_estandar[0]),
            _formato_estadistico(errores_estandar[1]),
            _formato_estadistico(t_estadisticos[0]),
            _formato_estadistico(t_estadisticos[1]),
            _formato_p(p_valores[0]),
            _formato_p(p_valores[1]),
            _significancia_texto(p_valores[0]),
            _significancia_texto(p_valores[1]),
            NIVEL_SIGNIFICANCIA,
            _formato_estadistico(dw),
            "Coinciden" if coincide_polyfit else "No coinciden",
        ],
    }
)

detalle = datos.reset_index(drop=True).rename(
    columns={COL_X: NOMBRE_X, COL_Y: NOMBRE_Y}
)
detalle[NOMBRE_PREDICCION] = Y_pred
detalle[NOMBRE_RESIDUO] = residuos

columnas_periodo = [col_periodo] if col_periodo is not None else []
columnas_detalle = columnas_periodo + [
    NOMBRE_X,
    NOMBRE_Y,
    NOMBRE_PREDICCION,
    NOMBRE_RESIDUO,
]
detalle = detalle[columnas_detalle]

hojas_excel = {
    "Resumen estadístico": resumen,
    "Datos y predicciones": detalle.drop(columns=[NOMBRE_RESIDUO]),
    "Residuos": detalle,
}

reporte = _reporte_texto(
    fuente_datos,
    NOMBRE_X,
    NOMBRE_Y,
    len(datos),
    beta_0,
    beta_1,
    r_squared,
    mse,
    inter_np,
    pend_np,
    coincide_polyfit,
    errores_estandar,
    t_estadisticos,
    p_valores,
    dw,
)

descarga_1, descarga_2 = st.columns(2)
with descarga_1:
    st.download_button(
        "Descargar resumen estadístico (CSV)",
        data=_csv_bytes(resumen),
        file_name="resumen_traspaso_cambiario.csv",
        mime="text/csv",
        key="descargar_resumen_csv",
    )
with descarga_2:
    st.download_button(
        "Descargar datos de la regresión (CSV)",
        data=_csv_bytes(detalle),
        file_name="datos_regresion_traspaso_cambiario.csv",
        mime="text/csv",
        key="descargar_datos_csv",
    )

descarga_3, descarga_4 = st.columns(2)
with descarga_3:
    st.download_button(
        "Descargar Excel completo (.xlsx)",
        data=_excel_bytes(hojas_excel),
        file_name="resultados_traspaso_cambiario.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        key="descargar_excel",
    )
with descarga_4:
    st.download_button(
        "Descargar reporte (TXT)",
        data=reporte.encode("utf-8"),
        file_name="reporte_traspaso_cambiario.txt",
        mime="text/plain",
        key="descargar_reporte_txt",
    )
