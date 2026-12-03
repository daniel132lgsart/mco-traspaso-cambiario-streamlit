# Traspaso cambiario en México con Streamlit: MCO, valores p y descargas

Aplicación web para estimar una regresión lineal simple por **Mínimos Cuadrados Ordinarios (MCO)** del traspaso del tipo de cambio FIX a la inflación mensual del INPC en México. Los coeficientes se calculan desde cero con álgebra matricial y NumPy; `statsmodels` se usa como complemento para la inferencia estadística.

La aplicación usa directamente las columnas ya calculadas `var_tc_fix` (X, en porcentaje) e `inflacion_mensual` (Y, en porcentaje) del archivo `datos_traspaso_cambiario.csv`. **No vuelve a calcular variaciones porcentuales** sobre los niveles del tipo de cambio ni del INPC.

## Funcionalidades

- Lectura automática de `datos_traspaso_cambiario.csv` si está en la carpeta del proyecto.
- Carga opcional de otro archivo CSV desde la barra lateral.
- Variables fijadas al estudio: X = `var_tc_fix`, Y = `inflacion_mensual`.
- Cálculo matricial de β₀ y β₁ con β = (XᵀX)⁻¹XᵀY.
- R², error cuadrático medio (MSE) y residuos.
- Errores estándar, estadísticos t y **valores p bilaterales** con n − 2 grados de libertad.
- Tabla de significancia estadística al 5 %.
- Estadístico **Durbin-Watson** con una explicación de sus limitaciones.
- Verificación de coeficientes contra `np.polyfit`.
- Gráfica de dispersión con la recta MCO y gráfica de residuos, con diseño limpio y cuadrícula suave.
- **Descarga PNG de 300 dpi debajo de cada gráfica**, lista para insertar en un reporte.
- Descarga de resultados en CSV, Excel y TXT.
- Conservación automática de la columna `fecha` en las descargas cuando existe.

## Archivos del repositorio

| Archivo | Para qué sirve |
|---|---|
| `app.py` | Aplicación principal de Streamlit |
| `datos_traspaso_cambiario.csv` | Base mensual del estudio: 46 observaciones de 2023-01 a 2026-10 |
| `requirements.txt` | Librerías que necesita la aplicación |
| `README.md` | Instrucciones y documentación |
| `.gitignore` | Evita subir el entorno virtual y archivos temporales |

No necesitas subir `.venv`, `__pycache__` ni archivos de descarga locales. El archivo `datos_traspaso_cambiario.csv` sí debe estar en la raíz del repositorio para que la app lo cargue por defecto.

## Datos de entrada

El CSV del estudio contiene estas columnas:

| Columna | Uso en la aplicación |
|---|---|
| `fecha` | Periodo mensual; se conserva en la vista previa y en las descargas |
| `tc_fix_nivel` | Nivel del tipo de cambio FIX; no se usa en la regresión |
| `inpc_nivel` | Nivel del INPC; no se usa en la regresión |
| `var_tc_fix` | **Variable independiente (X):** Variación mensual del tipo de cambio FIX (%), ya calculada |
| `inflacion_mensual` | **Variable dependiente (Y):** Inflación mensual del INPC (%), ya calculada |

Requisitos del archivo:

- Debe estar separado por comas.
- Se recomienda codificación UTF-8; si la lectura falla, la app reintenta con Latin-1.
- Debe incluir al menos `var_tc_fix` e `inflacion_mensual`.
- Las columnas adicionales se ignoran.
- `fecha` es opcional para que la app funcione, pero el CSV del estudio la incluye.
- No se aplican filtros por fecha: se usan todas las filas con X e Y numéricos válidos.

## Ejecutar localmente

Requisitos:

- Python 3.11 o superior.
- Git y una cuenta de GitHub para publicar el proyecto.
- Conexión a internet la primera vez, para instalar las dependencias.

### 1. Abrir una terminal en la carpeta del proyecto

```powershell
cd ruta\donde\estan\los\archivos
```

### 2. Crear y activar un entorno virtual

En Windows PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

En macOS o Linux:

```bash
python3 -m venv .venv
source .venv/bin/activate
```

### 3. Instalar dependencias

```powershell
python -m pip install -r requirements.txt
```

### 4. Ejecutar la aplicación

```powershell
python -m streamlit run app.py
```

Se abrirá una página en el navegador, normalmente en:

```text
http://localhost:8501
```

> Importante: no ejecutes `python app.py`. La forma correcta de iniciar una aplicación de Streamlit es con `streamlit run app.py` o `python -m streamlit run app.py`.

## Publicar el proyecto en GitHub

La opción más sencilla es usar la página web de GitHub:

1. Entra a GitHub y crea un repositorio nuevo.
2. Ponle un nombre, por ejemplo `mco-traspaso-cambiario-streamlit`.
3. Déjalo como repositorio público si quieres desplegarlo gratis en Streamlit Community Cloud.
4. No marques la opción de añadir un README ni un `.gitignore` si vas a subir los archivos de esta carpeta.
5. Dentro del repositorio, usa **Add file → Upload files**.
6. Sube `app.py`, `requirements.txt`, `README.md`, `.gitignore` y `datos_traspaso_cambiario.csv`.
7. Haz clic en **Commit changes**.

Los archivos deben quedar en la raíz del repositorio, no dentro de otra carpeta. Si el CSV no se sube, la app sigue funcionando, pero pedirá que se cargue un archivo desde la barra lateral.

### Opción con terminal y Git

Si Git está instalado:

```powershell
cd ruta\donde\estan\los\archivos
git init
git add .
git commit -m "Aplicacion MCO de traspaso cambiario"
git branch -M main
git remote add origin https://github.com/TU-USUARIO/TU-REPOSITORIO.git
git push -u origin main
```

Cambia `TU-USUARIO` y `TU-REPOSITORIO` por los datos reales.

## Desplegar en Streamlit Community Cloud

1. Entra a <https://share.streamlit.io> e inicia sesión con GitHub.
2. Autoriza el acceso a tus repositorios.
3. Haz clic en **Create app** o **New app**.
4. Selecciona el repositorio que acabas de crear.
5. Selecciona la rama `main`.
6. En **Main file path**, escribe:

   ```text
   app.py
   ```

7. En la configuración avanzada, elige una versión de Python compatible, por ejemplo 3.12 o 3.13.
8. Haz clic en **Deploy**.

Streamlit instalará automáticamente las librerías de `requirements.txt`. La app lee `datos_traspaso_cambiario.csv` desde el repositorio; si no está, permite subirlo desde la barra lateral. No necesita variables secretas: las descargas se generan en memoria.

Si cambias archivos en GitHub, Streamlit normalmente vuelve a desplegar la app. Si no lo hace, entra al panel de la app y usa **Reboot app**.

## Cómo usar la aplicación

1. Abre la app. Si `datos_traspaso_cambiario.csv` está junto a `app.py`, se carga automáticamente.
2. Para usar otro archivo, súbelo en la barra lateral. Debe incluir `var_tc_fix` e `inflacion_mensual`.
3. Revisa la vista previa, los coeficientes, la tabla de significancia, R², MSE y Durbin-Watson.
4. Consulta las dos gráficas y descarga cada una con el botón PNG que aparece debajo.
5. Ve a **6. Descargar resultados** para bajar el resumen, los datos, el Excel o el reporte.

## Uso con la base de traspaso cambiario

La app ya está configurada para el estudio; no hay que seleccionar variables:

- X: `var_tc_fix` — Variación mensual del tipo de cambio FIX (%)
- Y: `inflacion_mensual` — Inflación mensual del INPC (%)
- Periodo: 2023-01 a 2026-10
- Observaciones: 46

Los valores de X e Y se usan tal como vienen en el CSV. No se calculan variaciones, logaritmos ni escalamientos adicionales.

### Resultados de referencia con el CSV incluido

| Parámetro | Coeficiente | Error estándar | Estadístico t | Valor p bilateral |
|---|---:|---:|---:|---:|
| β₀ (intercepto) | 0.328678 | 0.043341 | 7.583501 | < 0.001 |
| β₁ (pendiente) | 0.004657 | 0.016866 | 0.276092 | 0.783770 |

| Métrica | Valor |
|---|---:|
| R² | 0.001729 |
| MSE | 0.082526 |
| Durbin-Watson | 1.296563 |

La pendiente estimada **no es estadísticamente significativa al 5 %** en esta muestra y el R² es muy bajo. Esto describe una asociación lineal débil en los datos; no demuestra causalidad ni descarta otros factores que afectan la inflación.

## Archivos que se pueden descargar

| Archivo | Contenido |
|---|---|
| `resumen_traspaso_cambiario.csv` | Resumen del modelo, coeficientes, errores estándar, t, valores p, significancia, R², MSE y Durbin-Watson |
| `datos_regresion_traspaso_cambiario.csv` | Fecha si existe, X, Y, predicción y residuo por observación |
| `resultados_traspaso_cambiario.xlsx` | Excel con las hojas **Resumen estadístico**, **Datos y predicciones** y **Residuos** |
| `reporte_traspaso_cambiario.txt` | Reporte completo en texto |
| `dispersion_traspaso_cambiario.png` | Gráfica de dispersión con la recta MCO, 300 dpi; botón debajo de la gráfica 1 |
| `residuos_traspaso_cambiario.png` | Gráfica de residuos, 300 dpi; botón debajo de la gráfica 2 |

Los dos PNG se descargan con los botones que están inmediatamente debajo de cada gráfica. Los archivos CSV, Excel y TXT se descargan en la sección **6. Descargar resultados**.

## Notas metodológicas

- Los coeficientes se calculan con la fórmula matricial original, no con `statsmodels`.
- Los errores estándar, los estadísticos t y los valores p se obtienen con `statsmodels` y usan n − 2 grados de libertad.
- Las pruebas t son bilaterales y suponen los supuestos convencionales de MCO: errores homocedásticos y sin autocorrelación.
- El MSE se calcula como la suma de residuos al cuadrado dividida entre n, igual que en la versión anterior de la aplicación.
- Un valor p pequeño no demuestra causalidad. Un valor p grande no demuestra que el efecto sea exactamente cero.
- Durbin-Watson es un indicio de autocorrelación lineal de primer orden; no es una prueba definitiva y sus valores críticos dependen del tamaño de muestra y del número de regresores.
- Si el ajuste es perfecto, la aplicación avisa que los errores estándar, los valores p y Durbin-Watson no están bien definidos.
- La app no recalcula las variaciones porcentuales: usa `var_tc_fix` e `inflacion_mensual` tal como están en el CSV.
- Los niveles `tc_fix_nivel` e `inpc_nivel` se conservan en el archivo original, pero no participan en la regresión.

## Problemas comunes

**`ModuleNotFoundError: No module named 'statsmodels'`**

Activa el entorno virtual e instala las dependencias:

```powershell
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

**La app no abre al ejecutar `python app.py`**

Ejecuta:

```powershell
python -m streamlit run app.py
```

**La app no encuentra `datos_traspaso_cambiario.csv`**

Coloca el CSV en la misma carpeta que `app.py` o súbelo desde la barra lateral. Si lo despliegas en Streamlit Cloud, asegúrate de haberlo subido al repositorio.

**La app indica que faltan columnas**

El CSV debe incluir al menos las columnas `var_tc_fix` e `inflacion_mensual`. Revisa los nombres y que el archivo esté separado por comas.

**Streamlit Cloud muestra un error de dependencias**

Revisa que `requirements.txt` esté en la raíz del repositorio y usa **Reboot app** en el panel de Streamlit Cloud.
