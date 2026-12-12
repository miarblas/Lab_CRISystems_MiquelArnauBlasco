import WebGUI
import HAL
import Frequency
import math
import cv2
import numpy as np

# --- PARÁMETROS CONFIGURABLES ---
ALTITUDE = 3.5                 # Altura de vuelo en metros
SEARCH_CENTER = (35.0, -35.0)  # Coordenadas aproximadas de la zona de búsqueda respecto al barco (0, 0)
TOTAL_VICTIMS = 6              # Número de personas a rescatar
SPIRAL_SPACING = 3.2           # Separación en metros entre vueltas de la espiral
MAX_SPIRAL_RADIUS = 25.0       # Radio máximo de búsqueda en metros
WAYPOINT_TOLERANCE = 0.6       # Distancia mínima para dar por alcanzado un punto
DUPLICATE_RADIUS = 3.5         # Radio en metros para no contar dos veces a la misma persona
MIN_WATER_RATIO = 0.70         # Mínimo porcentaje de mar en cámara para descartar barcos (70%)

FACE_CASCADE = cv2.CascadeClassifier(
    cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
)


def rotate_image(image, angle):
    """Rota la imagen alrededor de su centro sin recortar las esquinas."""
    h, w = image.shape[:2]
    diag = int(math.hypot(w, h))
    pad_x = (diag - w) // 2
    pad_y = (diag - h) // 2
    padded = cv2.copyMakeBorder(
        image, pad_y, pad_y, pad_x, pad_x, cv2.BORDER_CONSTANT, value=(0, 0, 0)
    )
    new_h, new_w = padded.shape[:2]
    matrix = cv2.getRotationMatrix2D((new_w // 2, new_h // 2), angle, 1.0)
    return cv2.warpAffine(padded, matrix, (new_w, new_h))


def is_boat_or_deck(frame):
    """
    Comprueba si hay un barco o plataforma de aterrizaje en escena midiendo
    la proporción de píxeles de agua frente a estructuras (cubierta, casco, helipuerto).
    """
    hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
    # Rango HSV del agua del mar en la simulación (tonos azulados/cian con saturación)
    lower_water = np.array([80, 35, 15], dtype=np.uint8)
    upper_water = np.array([140, 255, 235], dtype=np.uint8)
    water_mask = cv2.inRange(hsv, lower_water, upper_water)

    water_ratio = np.count_nonzero(water_mask) / float(water_mask.size)
    return water_ratio < MIN_WATER_RATIO, water_ratio


def has_skin_tone(roi_bgr):
    """
    Verifica en espacio YCrCb que el recuadro candidato contiene tonos de piel,
    descartando estructuras del barco, boyas o reflejos en el agua.
    """
    if roi_bgr is None or roi_bgr.size == 0:
        return False
    ycrcb = cv2.cvtColor(roi_bgr, cv2.COLOR_BGR2YCrCb)
    lower_skin = np.array([0, 133, 77], dtype=np.uint8)
    upper_skin = np.array([255, 173, 127], dtype=np.uint8)
    skin_mask = cv2.inRange(ycrcb, lower_skin, upper_skin)

    skin_ratio = np.count_nonzero(skin_mask) / float(skin_mask.size)
    return skin_ratio >= 0.22


def detect_person(frame):
    """
    Detecta víctimas filtrando previamente embarcaciones/zonas de aterrizaje
    y validando cada rostro por tamaño y tono de piel.
    """
    if frame is None or frame.size == 0:
        return False, frame

    display_frame = frame.copy()

    # 1. Regla anti-barco: si hay estructura/cubierta ocupando gran parte de la cámara, ignorar
    boat_present, water_ratio = is_boat_or_deck(frame)
    if boat_present:
        cv2.putText(
            display_frame,
            f"BARCO / CUBIERTA ({water_ratio*100:.0f}% agua) - IGNORANDO",
            (10, 30),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.55,
            (0, 165, 255),
            2,
        )
        return False, display_frame

    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)

    # 2. Búsqueda de rostros rotando la imagen cada 45 grados
    for angle in range(0, 360, 45):
        rotated_gray = gray if angle == 0 else rotate_image(gray, angle)
        rotated_bgr = frame if angle == 0 else rotate_image(frame, angle)

        faces = FACE_CASCADE.detectMultiScale(
            rotated_gray,
            scaleFactor=1.1,
            minNeighbors=5,
            minSize=(20, 20),
            maxSize=(85, 85),
        )

        for (fx, fy, fw, fh) in faces:
            face_roi = rotated_bgr[fy:fy + fh, fx:fx + fw]
            # 3. Validación de color de piel para descartar reflejos o partes pequeñas del barco
            if has_skin_tone(face_roi):
                cv2.putText(
                    display_frame,
                    f"VICTIMA DETECTADA ({angle} deg)",
                    (15, 30),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.7,
                    (0, 255, 0),
                    2,
                )
                return True, display_frame

    return False, display_frame


def is_new_victim(x, y, victims):
    """Comprueba si las coordenadas (x, y) corresponden a una víctima no registrada."""
    for vx, vy in victims:
        if math.hypot(x - vx, y - vy) < DUPLICATE_RADIUS:
            return False
    return True


def distance_2d(pos, target):
    return math.hypot(target[0] - pos[0], target[1] - pos[1])


# Enter sequential code!
HAL.takeoff(ALTITUDE)

state = "GO_TO_ZONE"
victims = []

# Parámetros de la espiral de Arquímedes: r = b * theta
b = SPIRAL_SPACING / (2.0 * math.pi)
theta = 0.0
step_arc = 1.0
current_target = (SEARCH_CENTER[0], SEARCH_CENTER[1])

while True:
    Frequency.tick()

    # Enter iterative code!
    pos = HAL.get_position()
    x, y = pos[0], pos[1]

    ventral_img = HAL.get_ventral_image()
    found, annotated_img = detect_person(ventral_img)

    # Detección activa tanto en el trayecto como durante la espiral
    if found and state in ("GO_TO_ZONE", "SPIRAL_SEARCH"):
        if is_new_victim(x, y, victims):
            victims.append((x, y))
            print(f"[RESCATE] Persona #{len(victims)} localizada en: ({x:.2f}, {y:.2f})")

    if annotated_img is not None:
        WebGUI.showLeftImage(annotated_img)

    if state == "GO_TO_ZONE":
        HAL.set_cmd_pos(SEARCH_CENTER[0], SEARCH_CENTER[1], ALTITUDE, 0.0)
        if distance_2d(pos, SEARCH_CENTER) < WAYPOINT_TOLERANCE:
            state = "SPIRAL_SEARCH"
            print("[INFO] Zona alcanzada. Iniciando búsqueda en espiral.")

    elif state == "SPIRAL_SEARCH":
        radius = b * theta
        if len(victims) >= TOTAL_VICTIMS or radius > MAX_SPIRAL_RADIUS:
            state = "RETURN_TO_BOAT"
            print(f"[INFO] Búsqueda finalizada ({len(victims)} víctimas). Volviendo al barco.")
            continue

        HAL.set_cmd_pos(current_target[0], current_target[1], ALTITUDE, 0.0)

        if distance_2d(pos, current_target) < WAYPOINT_TOLERANCE:
            d_theta = step_arc / max(radius, 0.8)
            theta += d_theta
            r_next = b * theta
            tx = SEARCH_CENTER[0] + r_next * math.cos(theta)
            ty = SEARCH_CENTER[1] + r_next * math.sin(theta)
            current_target = (tx, ty)

    elif state == "RETURN_TO_BOAT":
        HAL.set_cmd_pos(0.0, 0.0, ALTITUDE, 0.0)
        if distance_2d(pos, (0.0, 0.0)) < WAYPOINT_TOLERANCE:
            state = "LAND"
            print("[INFO] Sobre el barco. Aterrizando.")

    elif state == "LAND":
        HAL.land()
        print("\n--- RESUMEN DE VÍCTIMAS LOCALIZADAS ---")
        for i, (vx, vy) in enumerate(victims, 1):
            print(f"Víctima {i}: X = {vx:.2f} m, Y = {vy:.2f} m")
        break