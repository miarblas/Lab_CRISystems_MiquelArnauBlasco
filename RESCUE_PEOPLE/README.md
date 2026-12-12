# 🚁 Autonomous Maritime Search & Rescue Drone (Unibotics)

![Python](https://img.shields.io/badge/Python-3.8%2B-blue?logo=python&logoColor=white)
![OpenCV](https://img.shields.io/badge/OpenCV-4.x-green?logo=opencv&logoColor=white)
![Platform](https://img.shields.io/badge/Platform-Unibotics%20%7C%20ROS%2FGazebo-orange)
![Status](https://img.shields.io/badge/Status-Completed-brightgreen)

---

## 📑 Tabla de Contenidos

1. [Estructura del Repositorio](#-estructura-del-repositorio)
2. [Instrucciones de Instalación y Ejecución](#-instrucciones-de-instalación-y-ejecución)
3. [Cómo Funciona: Arquitectura y Algoritmos](#-cómo-funciona-arquitectura-y-algoritmos)
   - [Percepción Cenital y Control sin Yaw](#31-percepción-cenital-y-control-sin-yaw)
   - [Máquina de Estados Finitos (FSM)](#32-máquina-de-estados-finitos-fsm)
   - [Planificación de Trayectoria: Espiral de Arquímedes](#33-planificación-de-trayectoria-espiral-de-arquímedes)
   - [Pipeline de Visión Artificial (Resolución de Falsos Positivos)](#34-pipeline-de-visión-artificial-resolución-de-falsos-positivos)
4. [Ejemplos de Ejecución y Capturas de Pantalla](#-ejemplos-de-ejecución-y-capturas-de-pantalla)
5. [Análisis de Rendimiento y Métricas](#-análisis-de-rendimiento-y-métricas)
6. [Parámetros de Configuración](#-parámetros-de-configuración)
7. [Posibles Mejoras Futuras](#-posibles-mejoras-futuras)

---

## 📁 Estructura del Repositorio

```text
RESCUE_PEOPLE/
├── code.py      # Código fuente principal (control, navegación y visión)
├── README.md             # Documentación técnica del proyecto
└── docs/                 # Recursos multimedia para la memoria
    ├── simulation_spiral.mp4
    ├── webgui_detection_barco.mp4
    └── webgui_detection_persona.mp4
```

---

## 🚀 Instrucciones de Instalación y Ejecución

### Pasos para Ejecutar la Simulación
1. Accede al ejercicio **Drone Rescue People** dentro de Unibotics y espera a que el mundo de Gazebo y la terminal web inicialicen correctamente (`HAL initializing`).
2. Copia el contenido íntegro de `code.py` y pégalo en el editor de código de la plataforma.
3. Pulsa el botón **Play / Run** en la barra superior de Unibotics.
4. Abre la ventana de **WebGUI** para monitorizar en tiempo real la cámara ventral del dron y los estados del filtro de visión.
5. Observa en la consola inferior el registro en vivo de coordenadas y el informe final tras el aterrizaje.

---

## 🧠 Cómo Funciona: Arquitectura y Algoritmos

### 3.1. Percepción Cenital y Control sin Yaw
A diferencia de las aproximaciones basadas en cámara frontal, este sistema opera **exclusivamente con la cámara ventral o inferior del dron(`HAL.get_ventral_image()`)** apuntando perpendicularmente hacia la superficie marina:

* **Georreferenciación directa:** Al observar el plano horizontal del mar en vista cenital, cuando se valida un rostro en la imagen, la propia odometría `(X, Y)` del dron (`HAL.get_position()`) corresponde directamente a las coordenadas métricas de la víctima, evitando errores de proyección de perspectiva o estimación de profundidad.
* **Traslación pura (`Yaw = 0.0 rad`):** Todos los comandos de posición se envían mediante `HAL.set_cmd_pos(x, y, ALTITUDE, 0.0)`. Al bloquear el ángulo de guiñada (`yaw`) y mantener constante la altitud (`Z = 3.5 m`), el dron realiza desplazamientos holonómicos en el plano `XY` sin necesidad de controladores PID para orientar el morro hacia cada waypoint.

### 3.2. Máquina de Estados Finitos (FSM)

El comportamiento autónomo del dron está gobernado por una máquina de estados determinista ejecutada en cada ciclo de `Frequency.tick()`:

     ┌────────────────┐
     │    TAKEOFF     │
     └───────┬────────┘
             │  Altitud 3.5 m
             ▼
     ┌────────────────┐
     │   GO_TO_ZONE   │
     └───────┬────────┘
             │  Distancia < 0.6 m a (35.0, -35.0)
             ▼
     ┌────────────────┐
     │ SPIRAL_SEARCH  │
     └───────┬────────┘
             │  6 víctimas encontradas  O  radio > 25.0 m
             ▼
     ┌────────────────┐
     │ RETURN_TO_BOAT │
     └───────┬────────┘
             │  Distancia < 0.6 m
             ▼
     ┌────────────────┐
     │      LAND      │
     └────────────────┘

1. **`TAKEOFF`:** Elevación vertical desde la cubierta del barco hasta `3.5 m`.
2. **`GO_TO_ZONE`:** Tránsito directo desde el origen `(0.0, 0.0)` hasta el epicentro estimado del accidente `(35.0, -35.0)`.
3. **`SPIRAL_SEARCH`:** Exploración expansiva del área hasta alcanzar `TOTAL_VICTIMS = 6` o superar `MAX_SPIRAL_RADIUS = 25.0 m`.
4. **`RETURN_TO_BOAT`:** Regreso en línea recta a `(0.0, 0.0)` manteniendo la altura de seguridad.
5. **`LAND`:** Descenso controlado sobre el barco (`HAL.land()`) e impresión de la tabla resumen de rescate.

### 3.3. Planificación de Trayectoria: Espiral de Arquímedes

Para garantizar una cobertura exhaustiva desde el punto más probable del naufragio hacia el exterior sin dejar zonas sin explorar, se genera una **espiral de Arquímedes** definida en coordenadas polares:


$$
r(\theta) = b \cdot \theta, \qquad b = \frac{d}{2\pi}
$$


* **Cobertura y solapamiento:** A `3.5 m` de altitud, el campo de visión (FOV) de la cámara ventral abarca aproximadamente `3.6 m` de ancho en la superficie del agua. Fijando `SPIRAL_SPACING = 3.2` m,  cada vuelta solapa ligeramente con la anterior, asegurando que ningún superviviente quede entre anillos.
* **Paso de arco constante ($\Delta s$):** Incrementar $\theta$ de forma constante provocaría puntos excesivamente densos en el centro y muy dispersos en el exterior. Para mantener una separación lineal uniforme de $\Delta s = 1.0\text{ m}$ entre waypoints consecutivos, el paso angular se adapta dinámicamente al radio actual:


$$
\Delta \theta = \frac{\Delta s}{\max(r, 0.8)}
$$



$$
x_{\text{target}} = x_c + (b \cdot \theta)\cos(\theta), \qquad y_{\text{target}} = y_c + (b \cdot \theta)\sin(\theta)
$$


### 3.4. Pipeline de Visión Artificial (Resolución de Falsos Positivos)

#### Diagnóstico del problema inicial
Durante las primeras pruebas, el detector facial (`Haar Cascade`) operaba sin filtrado de entorno desde el instante del despegue. Como consecuencia, las texturas y líneas geométricas de la cubierta del barco provocaron un **falso positivo en `(0.90, -0.90)`** nada más despegar. Al contabilizar esa detección errónea como la primera víctima, el dron daba por terminada la búsqueda tras hallar solo 5 náufragos reales, dejando al sexto sin localizar.

#### Solución implementada: Filtrado en tres etapas
En lugar de desactivar la cámara por coordenadas (lo que fallaría si hubiese otros barcos en el mar), se diseñó un pipeline capaz de distinguir embarcaciones de personas en tiempo real:

1. **Etapa 1 — Discriminación de Barcos / Cubiertas (`Espacio HSV`):**
   * Se convierte el frame ventral a **HSV** y se segmentan los píxeles pertenecientes al agua del mar (`H ∈ [80, 140]`, `S ∈ [35, 255]`, `V ∈ [15, 235]`).
   * Si la proporción de agua en la imagen es inferior al **70 %** (`MIN_WATER_RATIO = 0.70`), el sistema determina que está sobrevolando un barco, muelle o plataforma y descarta el frame mostrando un aviso en `WebGUI`.
2. **Etapa 2 — Invarianza Rotacional (`Rotación Afín 2D + Haar Cascade`):**
   * Dado que las personas flotando presentan orientaciones aleatorias y el clasificador Haar requiere verticalidad, cada frame válido se rota en memoria cada **45°** (`0°` a `315°`) aplicando padding previo (`cv2.copyMakeBorder`) para no recortar las esquinas.
3. **Etapa 3 — Validación Cromática de Piel (`Espacio YCrCb`) y Escala:**
   * Cada candidato detectado por Haar (acotado entre `20x20` y `85x85` px) se evalúa en el espacio **YCrCb** (`Cr ∈ [133, 173]`, `Cb ∈ [77, 127]`).
   * Se exige que al menos el **22 %** de la región contenga crominancia de piel humana, descartando reflejos especulares en las olas o boyas.
4. **Deduplicación Espacial:**
   * Toda detección válida se compara mediante distancia euclídea frente a las víctimas ya guardadas; si existe otra a menos de `DUPLICATE_RADIUS = 3.5 m`, se ignora para evitar duplicados entre frames consecutivos.

---

## 📸 Ejemplos de Ejecución y Capturas de Pantalla

### 1. Trayectoria en Espiral y Entorno 3D (Gazebo)
El dron abandona el barco en `(0, 0)`, alcanza `(35, -35)` y describe la espiral de Arquímedes sobre el grupo de náufragos manteniendo `Yaw = 0`:


https://github.com/user-attachments/assets/64b197f8-4a54-41c7-a4b2-5c911c0104ea


### 2. Visualización en `WebGUI` (Filtro Anti-Barco vs. Detección)
* **Sobre embarcación:** Al despegar o cruzar sobre un casco, `WebGUI` muestra en naranja `BARCO / CUBIERTA (X% agua) - IGNORANDO`.
* **En mar abierto:** Al centrar una víctima, `WebGUI` confirma en verde `VICTIMA DETECTADA (angle deg)`.


https://github.com/user-attachments/assets/495be3b8-9dcb-47e6-b8e6-24a5d6928fed



https://github.com/user-attachments/assets/a0237830-a364-4646-979b-d1ada0944a29



### 3. Salida Real en Consola y Resumen de Rescate
Resultado obtenido tras completar una misión íntegra con los 6 supervivientes localizados sin falsos positivos:

```text
root@733148d8938f:/# HAL initializing
[INFO] Zona alcanzada. Iniciando búsqueda en espiral.
[RESCATE] Persona #1 localizada en: (34.63, -34.61)
[RESCATE] Persona #2 localizada en: (37.46, -32.37)
[RESCATE] Persona #3 localizada en: (30.97, -38.15)
[RESCATE] Persona #4 localizada en: (40.52, -37.74)
[RESCATE] Persona #5 localizada en: (41.41, -34.18)
[RESCATE] Persona #6 localizada en: (38.39, -28.95)
[INFO] Búsqueda finalizada (6 víctimas). Volviendo al barco.
[INFO] Sobre el barco. Aterrizando.

--- RESUMEN DE VÍCTIMAS LOCALIZADAS ---
Víctima 1: X = 34.63 m, Y = -34.61 m
Víctima 2: X = 37.46 m, Y = -32.37 m
Víctima 3: X = 30.97 m, Y = -38.15 m
Víctima 4: X = 40.52 m, Y = -37.74 m
Víctima 5: X = 41.41 m, Y = -34.18 m
Víctima 6: X = 38.39 m, Y = -28.95 m
```

---

## 📊 Análisis de Rendimiento y Métricas

### Comparativa Antes vs. Después del Filtrado Multi-Espacio

| Métrica | Versión Inicial (Solo Haar) | Versión Final (`HSV` + `Haar` + `YCrCb`) |
| :--- | :---: | :---: |
| **Falsos positivos sobre el barco** | `1` (en `(0.90, -0.90)`) | **`0` (100 % descartados)** |
| **Víctimas reales rescatadas** | `5 / 6` (83.3 %) | **`6 / 6` (100 %)** |
| **Duplicados por víctima** | `0` | **`0`** |
| **Radio máximo alcanzado en espiral** | ~`11.2 m` (aborto prematuro) | **~`9.8 m` (búsqueda completa)** |
| **Tiempo total de misión** | ~`68 s` | **~`75 s`** |

### Rendimiento Computacional y Precisión Espacial
* **Coste de procesamiento por frame:** La comprobación inicial de máscara `HSV` opera mediante operaciones vectorizadas de NumPy en `< 1.5 ms`. Cuando se ejecuta la batería completa de 8 rotaciones de `Haar Cascade` (cada 45°), el tiempo de cómputo ronda los `18–25 ms` por iteración, permitiendo mantener una frecuencia estable de **20–30 Hz** sin bloquear el bucle de control de vuelo (`Frequency.tick()`).
* **Error de georreferenciación:** Dado que la posición se registra en el instante en que el rostro entra en el área válida de la cámara ventral a `3.5 m` de altura, la desviación máxima respecto al centro geométrico real de cada persona es inferior a **$\pm 1.2\text{ m}$**, precisión más que suficiente para las maniobras de aproximación de una embarcación de salvamento.

---

## ⚙️ Parámetros de Configuración

Todos los hiperparámetros del sistema están centralizados en la cabecera del script para facilitar su ajuste según las condiciones de visibilidad o dimensiones del escenario:

| Parámetro | Valor | Unidad | Función |
| :--- | :---: | :---: | :--- |
| `ALTITUDE` | `3.5` | `m` | Altitud constante de operación durante la búsqueda. |
| `SEARCH_CENTER` | `(35.0, -35.0)` | `m` | Centro relativo `(X, Y)` donde comienza la espiral. |
| `TOTAL_VICTIMS` | `6` | `personas` | Criterio de parada por éxito de misión. |
| `SPIRAL_SPACING` | `3.2` | `m` | Separación radial entre anillos consecutivos. |
| `MAX_SPIRAL_RADIUS` | `25.0` | `m` | Límite máximo de expansión de la espiral. |
| `WAYPOINT_TOLERANCE` | `0.6` | `m` | Umbral de distancia para validar cada waypoint. |
| `DUPLICATE_RADIUS` | `3.5` | `m` | Radio mínimo de exclusión entre víctimas distintas. |
| `MIN_WATER_RATIO` | `0.70` | `% (0-1)` | Porcentaje mínimo de píxeles de mar exigido para validar el frame. |

---

## 🔮 Posibles Mejoras Futuras

* **Centrado fino sobre la víctima (Visual Servoing):** Al detectar una cara en el borde del encuadre, realizar un breve ajuste de posición para centrar el rostro en el píxel `(W/2, H/2)` de la cámara ventral antes de registrar la coordenada, reduciendo el error de localización a `< 0.2 m`.
* **Control continuo por velocidad (`HAL.set_cmd_vel`):** Sustituir los waypoints discretos por un controlador proporcional de velocidad tangencial y radial para suavizar la trayectoria de la espiral y reducir el tiempo total de vuelo.
* **Conversión automática GPS $\rightarrow$ UTM:** Integrar la librería `utm` para calcular automáticamente `SEARCH_CENTER` a partir de coordenadas geográficas `(lat, lon)` reales del buque y de la baliza de emergencia.
