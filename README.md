# AGROTECH DASHBOARD - RETO AGROTECH 2026

Plataforma integral de agricultura de precisión para la monitorización agronómica en tiempo real, ingesta de telemetría IoT, gestión multi-parcela, control de acceso basado en roles y generación automatizada de informes ejecutivos en PDF.

---

## Tabla de Contenidos

1. [Introducción](#introducción)
2. [Objetivo del Proyecto](#objetivo-del-proyecto)
3. [Arquitectura del Sistema](#arquitectura-del-sistema)
4. [Conceptos Básicos y Componentes](#conceptos-básicos-y-componentes)
5. [Esquema de Base de Datos (SQLite)](#esquema-de-base-de-datos-sqlite)
6. [Motor de Informes Agronómicos en PDF](#motor-de-informes-agronómicos-en-pdf)
7. [Tecnologías Utilizadas](#tecnologías-utilizadas)
8. [Estructura del Proyecto](#estructura-del-proyecto)
9. [Instalación](#instalación)
10. [Cómo Ejecutar el Sistema](#cómo-ejecutar-el-sistema)
11. [Referencia de Endpoints API](#referencia-de-endpoints-api)
12. [Resolución de Problemas Frecuentes](#resolución-de-problemas-frecuentes)
13. [Licencia](#licencia)

---

## Introducción

En este proyecto se ha desarrollado un sistema integral de monitorización agrícola en tiempo real para el **II Reto Agrotech 2026**.

El sistema recolecta datos periódicos transmitidos por sensores multivariable (temperatura ambiente, temperatura del suelo, humedad del suelo, luminosidad y pH), los procesa mediante una API REST desarrollada en FastAPI, los almacena de forma persistente en una base de datos SQLite configurada en modo WAL (`agrotech.db`) y los visualiza en tiempo real a través de un panel web interactivo construido con Reflex, protegido mediante control de acceso, gestión de sesiones y exportación de auditorías agronómicas en PDF.

---

## Objetivo del Proyecto

Implementar una arquitectura modular *end-to-end* orientada a IoT e ingeniería agrícola:

* **Simulación e Ingesta IoT:** Generación y recepción automatizada de telemetría progresiva multi-parcela con variabilidad realista y metadatos de estado de batería.
* **Backend API REST y WebSockets:** Validación mediante esquemas Pydantic, persistencia transaccional concurrente, disparo automático de alertas fuera de umbral y difusión en tiempo real.
* **Seguridad e Identidad:** Autenticación con almacenamiento local de credenciales cifradas, persistencia de sesión en cliente, control de roles (`administrador`, `tecnico_agricola`, `usuario`) y protección de rutas.
* **Frontend Dashboard:** Panel web reactivo y responsivo con actualización periódica cada 5 segundos, gráficas históricas interactivas con zoom y filtros temporales, configuración personalizada de umbrales por parcela y modo claro/oscuro.
* **Auditoría y Reportes Ejecutivos:** Generación dinámica de informes agronómicos en PDF con cálculo estadístico, gráficas de evolución temporal y consolidación de registros en bloques de 15 minutos.
* **Orquestación:** Ejecución y cierre coordinado de todo el ecosistema mediante un único punto de entrada.

---

## Arquitectura del Sistema

La plataforma opera mediante tres servicios desacoplados coordinados por `arrancar.py`, compartiendo una base de datos SQLite en modo **WAL (Write-Ahead Logging)** para permitir lecturas simultáneas desde el panel web mientras se registran paquetes de telemetría sin bloqueos:

```text
+-----------------------+     HTTP POST (JSON / 5s)     +-------------------------------+
|     simulador.py      | ----------------------------> |            api.py             |
| (Nodos IoT / ESP32)   |   /api/sensors/{id}/data      |   FastAPI + Uvicorn (:8001)   |
+-----------------------+                               +---------------+---------------+
                                                                        |
                                                                  SQLite (WAL)
                                                                        |
                                                                        v
+-----------------------+     WebSockets / Estado       +-------------------------------+
|     Navegador Web     | <---------------------------> |      panel_web (Reflex)       |
|   (localhost:3000)    |    Auto-refresh cada 5s       | Frontend (:3000) / WS (:8002) |
+-----------------------+                               +---------------+---------------+
                                                                        |
                                                                        v
                                                        +-------------------------------+
                                                        |     generador_reportes.py     |
                                                        |    Matplotlib + FPDF2 (.pdf)  |
                                                        +-------------------------------+
```

### Mapa de Puertos Locales

| Servicio | Tecnología | Dirección Local | Función |
| :--- | :--- | :--- | :--- |
| **Interfaz Web (Frontend)** | Reflex (React/Next.js) | `http://localhost:3000` | Panel de control, gestión de parcelas, usuarios e informes |
| **Servidor de Eventos (Backend UI)** | Reflex Server | `http://localhost:8002` | Sincronización de estado reactivo y WebSockets de interfaz |
| **API de Telemetría IoT** | FastAPI + Uvicorn | `http://localhost:8001` | Ingesta de sensores, consultas históricas y Swagger UI (`/docs`) |

---

## Conceptos Básicos y Componentes

### 1. API REST y Backend (`api.py`)

Desarrollada en FastAPI y ejecutada sobre Uvicorn en el puerto `8001`. Sus responsabilidades principales son:

* Inicializar y verificar la integridad del esquema relacional en `agrotech.db` al arrancar (`lifespan`).
* Recibir y validar las mediciones enviadas por los nodos IoT (`POST /api/sensors/{sensor_id}/data`).
* Evaluar cada lectura frente a los umbrales configurados para la parcela correspondiente y registrar incidencias en la tabla `alerts`.
* Exponer endpoints de consulta de parcelas, inventario de sensores, filtrado histórico por rango de fechas y canales WebSocket (`/ws/parcels/{parcel_id}`) para transmisión continua.

### 2. Módulo de Autenticación y Gestión de Usuarios (`login.py` y `gestor_usuarios.py`)

Componentes de Reflex encargados de la seguridad y administración de cuentas:

* Verificación de credenciales contra contraseñas cifradas en base de datos (`passlib[bcrypt]` / hashes SHA-256).
* Gestión de estado persistente mediante `rx.LocalStorage` para conservar la sesión activa entre recargas.
* Panel de administración (`usuarios_ui.py`) exclusivo para administradores, permitiendo alta de usuarios, cambio de contraseñas, asignación de roles y eliminación de cuentas.

### 3. Panel Web Dashboard (`panel_web/`)

Aplicación *full-stack* construida íntegramente en Python mediante Reflex:

* **Barrera de Acceso (`panel_web.py` y `ui_shared.py`):** Verifica la sesión activa antes de renderizar vistas protegidas y adapta los menús según el rol del usuario.
* **Vista Principal (`dashboard_ui.py` y `dashboard_state.py`):**
  * Selector dinámico de parcela activa.
  * 5 tarjetas KPI superiores con actualización automática cada 5 segundos e indicadores visuales de estado (`Óptimo`, `Crítico Alto`, `Crítico Bajo`, `En Mantenimiento`).
  * Gráfica interactiva de evolución histórica con pestañas por variable, filtro por fecha de inicio/fin y controles de zoom (`100%` a `400%`).
  * Registro desplegable con las últimas 15 lecturas recibidas y acceso directo a la exportación en PDF.
* **Gestión de Parcelas (`gestor_parcelas.py`, `parcelas_ui.py` y `modal_config_parcela.py`):**
  * Alta, edición y seguimiento de múltiples parcelas (Parcela Norte, Parcela Sur, Invernadero Principal, Viñedo Este, Huerto Central, etc.).
  * Ficha agronómica editable: cultivo asignado, superficie en hectáreas, ubicación, estado operativo (`Operativa` / `En mantenimiento`) y notas del cuaderno de campo.
  * Configuración individual de umbrales mínimos y máximos (`*_min`, `*_max`) para cada una de las 5 variables medidas.

### 4. Simulador IoT Multi-Parcela (`simulador.py`)

Script autónomo que emula una red de campo compuesta por **5 parcelas y 25 sensores activos** (`p1_*` a `p5_*`), enviando paquetes JSON cada 5 segundos contra la API REST:

* `p{id}_temp_amb`: Temperatura ambiente (`ºC`)
* `p{id}_temp_suelo`: Temperatura del suelo (`ºC`)
* `p{id}_humedad`: Humedad del suelo (`%`)
* `p{id}_lux`: Luminosidad solar (`lux`)
* `p{id}_ph`: Acidez del suelo (`pH`)

Incorpora evolución progresiva realista de las curvas diarias, marcas temporales en formato ISO-8601 y telemetría de hardware (nivel de batería del nodo) serializada en el campo `raw`.

### 5. Script de Orquestación (`arrancar.py`)

Orquestador multi-proceso desarrollado con `subprocess` que lanza en orden controlado la API REST (`uvicorn` en puerto `8001`), el simulador IoT (`simulador.py`) y el servidor web de Reflex (`panel_web`), capturando señales de interrupción (`Ctrl+C`) para terminar ordenadamente todos los subprocesos sin dejar puertos bloqueados ni archivos temporales corruptos.

---

## Esquema de Base de Datos (SQLite)

El archivo `agrotech.db` se crea y puebla automáticamente en el primer arranque con las siguientes tablas relacionales:

| Tabla | Columnas Principales | Descripción |
| :--- | :--- | :--- |
| `users` | `id`, `username`, `password_hash`, `role` | Credenciales cifradas y roles de acceso al sistema |
| `parcels` | `id`, `name`, `location`, `crop`, `area`, `en_mantenimiento`, `notes`, `temp_amb_min/max`, `temp_suelo_min/max`, `humedad_min/max`, `lux_min/max`, `ph_min/max` | Catálogo de parcelas, metadatos agronómicos y umbrales personalizados por sensor |
| `sensors` | `id`, `parcel_id`, `type`, `unit`, `description`, `threshold_low`, `threshold_high` | Inventario de dispositivos IoT vinculados a cada parcela |
| `sensor_data` | `id`, `sensor_id`, `timestamp`, `value`, `raw` | Histórico de series temporales de todas las lecturas registradas |
| `alerts` | `id`, `sensor_id`, `timestamp`, `type`, `message`, `acknowledged` | Registro de incidencias disparadas fuera de rango y estado de revisión |

### Parámetros y Umbrales Agronómicos por Defecto

| Parámetro | Sufijo Sensor | Unidad | Mínimo Óptimo | Máximo Óptimo |
| :--- | :--- | :--- | :--- | :--- |
| Temperatura Ambiente | `_temp_amb` | `ºC` | `15.0` | `32.0` |
| Temperatura del Suelo | `_temp_suelo` | `ºC` | `12.0` | `28.0` |
| Humedad del Suelo | `_humedad` | `%` | `40.0` | `85.0` |
| Luminosidad | `_lux` | `lux` | `200.0` | `50000.0` |
| Acidez del Suelo | `_ph` | `pH` | `5.5` | `7.5` |

---

## Motor de Informes Agronómicos en PDF

El módulo `panel_web/panel_web/generador_reportes.py` integra **SQLite**, **NumPy**, **Matplotlib (backend `Agg`)** y **FPDF2** para generar informes ejecutivos descargables desde el panel web filtrados por parcela y rango de fechas:

1. **Página 1 — Ficha Ejecutiva y Resumen Estadístico:**
   * Metadatos de la parcela (nombre, cultivo, superficie, estado operativo, período analizado y volumen total de muestras).
   * Tres tarjetas KPI resumen: *Cumplimiento Óptimo (%)*, *Sensores en Rango (X/5)* y *Alertas en Período*.
   * Tabla estadística detallada por sensor (*Rango Óptimo, Valor Actual, Mínimo, Media, Máximo, % Óptimo, Alertas y Estado*).
   * Síntesis agronómica automatizada y observaciones del cuaderno de campo.
2. **Página 2 — Evolución Histórica por Sensor:**
   * Gráficas temporales apiladas de alta resolución (`160 DPI`) con franja verde de zona óptima, líneas de límite máximo y mínimo, consolidación adaptativa por ventanas temporales, detección de intervalos sin señal y resaltado en rojo de tramos fuera de umbral.
3. **Páginas 3+ — Auditoría de Desviaciones e Historial Consolidado:**
   * Listado cronológico de desviaciones detectadas fuera de los umbrales configurados.
   * Historial completo agrupado en **bloques consolidados de 15 minutos** con diagnóstico operativo por tramo.

---

## Tecnologías Utilizadas

* **Lenguaje:** Python 3.11+ (recomendado Python 3.12)
* **Backend API y Tiempo Real:** FastAPI, Uvicorn, Pydantic, WebSockets
* **Frontend Full-Stack:** Reflex (gestión de estado reactivo y componentes UI)
* **Base de Datos:** SQLite3 (Modo WAL para concurrencia de lectura/escritura)
* **Seguridad y Criptografía:** Passlib (bcrypt), Python-JOSE, Hashlib
* **Análisis y Generación de Informes:** FPDF2, Matplotlib, NumPy
* **Cliente HTTP:** Requests
* **Control de Versiones:** Git, GitHub

---

## Estructura del Proyecto

```text
Agrotech/
├── funcs/                              # Utilidades compartidas de base de datos, seguridad y semillas
├── panel_web/                          # Aplicación Full-Stack en Reflex
│   ├── assets/                         # Recursos estáticos públicos (favicons e iconos)
│   ├── panel_web/                      # Código fuente modular del panel web
│   │   ├── components/                 # Componentes de interfaz de usuario (UI)
│   │   │   ├── __init__.py
│   │   │   ├── dashboard_ui.py         # Vista principal: KPIs, gráficas, filtros y lecturas
│   │   │   ├── modal_config_parcela.py # Modal de configuración de umbrales, cultivo y mantenimiento
│   │   │   ├── parcelas_helpers.py     # Funciones auxiliares y formateo de parcelas
│   │   │   ├── parcelas_ui.py          # Vista de gestión, alta y edición de parcelas
│   │   │   └── usuarios_ui.py          # Panel de administración de usuarios y roles
│   │   ├── __init__.py
│   │   ├── dashboard_state.py          # Estado reactivo global (EstadoAgrotech) y consultas SQLite
│   │   ├── generador_reportes.py       # Motor de generación de informes PDF y gráficas Matplotlib
│   │   ├── gestor_parcelas.py          # Lógica CRUD y metadatos agronómicos de parcelas
│   │   ├── gestor_usuarios.py          # Lógica CRUD, hashing de contraseñas y control de acceso
│   │   ├── login.py                    # Pantalla y gestión de estado de autenticación
│   │   ├── panel_web.py                # Punto de entrada de la app Reflex, rutas y tema global
│   │   └── ui_shared.py                # Barra de navegación, estilos globales y componentes comunes
│   └── rxconfig.py                     # Configuración de Reflex (puerto backend 8002 y CORS)
├── .gitignore                          # Exclusión de entornos virtuales, caché y archivos temporales
├── api.py                              # Servidor REST API y WebSockets en FastAPI (puerto 8001)
├── arrancar.py                         # Orquestador maestro (levanta API + Simulador + Reflex)
├── simulador.py                        # Simulador progresivo de 5 parcelas y 25 sensores IoT
├── requirements.txt                    # Dependencias principales de Python
├── README.md                           # Documentación técnica del repositorio
└── LICENSE                             # Licencia GNU GPLv3
```

---

## Instalación

### 1. Clonar el repositorio

```bash
git clone https://github.com/juaansanchezz06/Agrotech.git
cd Agrotech
```

### 2. Crear y activar el entorno virtual

**En Linux / Ubuntu / macOS:**

Asegúrate de disponer de `python3-pip` y `python3-venv` instalados en el sistema:

```bash
sudo apt update
sudo apt install python3-pip python3-venv -y
python3 -m venv .venv
source .venv/bin/activate
```

**En Windows (PowerShell / CMD):**

```powershell
python -m venv .venv
.venv\Scripts\activate
```

Al activarse correctamente, aparecerá el prefijo `(.venv)` en la terminal.

### 3. Instalar las dependencias de Python

```bash
pip install --upgrade pip
pip install -r requirements.txt
```

*(Nota: Durante la primera ejecución de Reflex, el framework descargará e inicializará automáticamente su entorno de compilación frontend; este proceso puede tardar entre 1 y 2 minutos la primera vez).*

---

## Cómo Ejecutar el Sistema

### Opción A: Modo Simplificado (Recomendado)

Inicia simultáneamente la API REST, el simulador de sensores y el panel web con un único comando desde la raíz del proyecto:

```bash
python arrancar.py
```

* **Panel Web (Interfaz Principal):** `http://localhost:3000`
* **Servidor de Eventos Reflex:** `http://localhost:8002`
* **API REST y Documentación Swagger:** `http://localhost:8001` (`http://localhost:8001/docs`)
* **Credenciales por defecto del administrador:**
  * **Usuario:** `admin`
  * **Contraseña:** `admin123`

Para detener todos los servicios limpiamente a la vez, pulsa `Ctrl + C` en la terminal.

### Opción B: Ejecución Manual en Terminales Separadas

Si deseas supervisar los registros (*logs*) de cada servicio de forma independiente, abre tres terminales con el entorno virtual `.venv` activado:

**Terminal 1 — Servidor API REST (Puerto 8001):**

```bash
uvicorn api:app --port 8001 --reload
```

**Terminal 2 — Simulador de Sensores IoT:**

```bash
python simulador.py
```

**Terminal 3 — Panel Web Dashboard (Reflex):**

```bash
cd panel_web
reflex run
```

---

## Referencia de Endpoints API

| Método | Endpoint | Descripción | Cuerpo / Parámetros |
| :--- | :--- | :--- | :--- |
| `POST` | `/api/auth/login` | Validación de credenciales de usuario | `{"username": "...", "password": "..."}` |
| `GET` | `/api/parcels` | Lista todas las parcelas registradas | — |
| `GET` | `/api/parcels/{id}/sensors` | Obtiene los sensores asociados a una parcela | `id` (entero) |
| `POST` | `/api/sensors/{sensor_id}/data` | Ingesta de nueva lectura desde nodo IoT o simulador | `{"sensor_id": "p1_temp_amb", "timestamp": "...", "value": 24.5, "raw": "..."}` |
| `GET` | `/api/sensors/{sensor_id}/data` | Consulta el histórico filtrado de un sensor | Query: `from`, `to`, `limit` (por defecto `100`) |
| `GET` | `/api/dashboard` | Comprobación de estado (*healthcheck*) de la API | — |
| `WS` | `/ws/parcels/{parcel_id}` | Canal WebSocket para transmisión continua en tiempo real | `parcel_id` (entero) |

### Ejemplo de Payload enviado por un nodo sensor (`POST`)

```json
{
  "sensor_id": "p1_temp_amb",
  "timestamp": "2026-12-07T12:00:00+01:00",
  "value": 24.8,
  "raw": "{\"bateria\": 96}"
}
```

---

## Licencia

Proyecto publicado bajo la licencia **GNU General Public License v3.0 or later (GPL-3.0-or-later)**. Consulta el archivo `LICENSE` para obtener todos los detalles legales.