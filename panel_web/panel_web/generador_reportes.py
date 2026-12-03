import io
import sqlite3
from datetime import datetime
from typing import Any

import matplotlib
matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
from fpdf import FPDF

# (clave, nombre, unidad, col_min, col_max, def_min, def_max, color_hex, decimales, etiqueta_corta)
METRICAS_INFORME = [
    ("temp_amb", "Temperatura Ambiente", "ºC", "temp_amb_min", "temp_amb_max", 15.0, 32.0, "#12a14b", 1, "T.Amb"),
    ("temp_suelo", "Temperatura del Suelo", "ºC", "temp_suelo_min", "temp_suelo_max", 12.0, 28.0, "#2563eb", 1, "T.Suelo"),
    ("humedad", "Humedad del Suelo", "%", "humedad_min", "humedad_max", 40.0, 85.0, "#0891b2", 1, "Hum"),
    ("lux", "Luminosidad", "lx", "lux_min", "lux_max", 200.0, 50000.0, "#d97706", 0, "Lux"),
    ("ph", "pH del Suelo", "pH", "ph_min", "ph_max", 5.5, 7.5, "#7c3aed", 2, "pH"),
]


class InformeAgrotechPDF(FPDF):
    def __init__(self, nombre_parcela: str, ubicacion: str, usuario: str):
        super().__init__()
        self.nombre_parcela = nombre_parcela
        self.ubicacion = ubicacion
        self.usuario = usuario

    def header(self):
        self.set_fill_color(22, 101, 52)
        self.rect(0, 0, 210, 28, "F")

        self.set_text_color(255, 255, 255)
        self.set_font("Helvetica", "B", 15)
        self.set_xy(12, 7)
        self.cell(0, 7, "AGROTECH - INFORME AGRONÓMICO EJECUTIVO", new_x="LMARGIN", new_y="NEXT")

        self.set_font("Helvetica", "", 9)
        self.set_x(12)
        fecha_emision = datetime.now().strftime("%d/%m/%Y %H:%M")
        sub = f"Parcela: {self.nombre_parcela} ({self.ubicacion})  |  Emitido por: {self.usuario}  |  {fecha_emision}"
        self.cell(0, 6, sub, new_x="LMARGIN", new_y="NEXT")
        self.set_y(34)

    def footer(self):
        self.set_y(-15)
        self.set_font("Helvetica", "I", 8)
        self.set_text_color(128, 128, 128)
        self.cell(0, 10, f"Plataforma IoT Agrotech  -  Página {self.page_no()}/{{nb}}", align="C")


def _construir_filtro_fechas(fecha_inicio: str, fecha_fin: str) -> tuple[list[str], list[Any]]:
    condiciones: list[str] = []
    params: list[Any] = []
    if fecha_inicio:
        condiciones.append("substr(timestamp, 1, 10) >= ?")
        params.append(fecha_inicio)
    if fecha_fin:
        condiciones.append("substr(timestamp, 1, 10) <= ?")
        params.append(fecha_fin)
    return condiciones, params


def _obtener_metadatos_y_rangos(
    cursor: sqlite3.Cursor, parcela_id: int
) -> tuple[str, str, str, int, str, dict[str, tuple[float, float]]]:
    cursor.execute("PRAGMA table_info(parcels)")
    cols_parcels = {row[1] for row in cursor.fetchall()}

    ubicacion = "Sector asignado"
    cultivo = "No especificado"
    superficie = "1.5 ha"
    en_mantenimiento = 0
    notas_campo = ""
    rangos_bd = {m[0]: (m[5], m[6]) for m in METRICAS_INFORME}

    if "location" in cols_parcels:
        cursor.execute("SELECT location FROM parcels WHERE id = ?", (parcela_id,))
        row_loc = cursor.fetchone()
        if row_loc and row_loc[0]:
            ubicacion = str(row_loc[0])

    if {"crop", "area", "en_mantenimiento", "notes"}.issubset(cols_parcels):
        cursor.execute(
            "SELECT COALESCE(crop, 'No especificado'), COALESCE(area, '1.5 ha'), "
            "COALESCE(en_mantenimiento, 0), COALESCE(notes, '') FROM parcels WHERE id = ?",
            (parcela_id,),
        )
        row_meta = cursor.fetchone()
        if row_meta:
            cultivo = str(row_meta[0])
            superficie = str(row_meta[1])
            en_mantenimiento = int(row_meta[2])
            notas_campo = str(row_meta[3]).strip()

    if "temp_amb_min" in cols_parcels:
        select_cols = ", ".join(
            f"COALESCE({m[3]}, {m[5]}), COALESCE({m[4]}, {m[6]})" for m in METRICAS_INFORME
        )
        cursor.execute(f"SELECT {select_cols} FROM parcels WHERE id = ?", (parcela_id,))
        row_r = cursor.fetchone()
        if row_r:
            for idx, m in enumerate(METRICAS_INFORME):
                rangos_bd[m[0]] = (float(row_r[idx * 2]), float(row_r[idx * 2 + 1]))

    return ubicacion, cultivo, superficie, en_mantenimiento, notas_campo, rangos_bd


def _generar_panel_graficas(series_datos: dict[str, dict[str, Any]]) -> io.BytesIO | None:
    metricas_con_datos = [m for m in METRICAS_INFORME if series_datos.get(m[0], {}).get("puntos")]
    if not metricas_con_datos:
        return None

    filas = len(metricas_con_datos)
    fig, axes = plt.subplots(filas, 1, figsize=(8.2, 1.98 * filas), dpi=150)
    if filas == 1:
        axes = [axes]

    for ax, (clave, nombre, unidad, _, _, _, _, color, _, _) in zip(axes, metricas_con_datos):
        info = series_datos[clave]
        fechas, valores = zip(*info["puntos"])
        r_min, r_max = info["r_min"], info["r_max"]

        ax.plot(fechas, valores, color=color, linewidth=1.7, label=f"{nombre} ({unidad})")
        ax.axhline(r_max, color="#ef4444", linestyle="--", linewidth=1.0, alpha=0.8, label=f"Máx ({r_max})")
        ax.axhline(r_min, color="#ef4444", linestyle="--", linewidth=1.0, alpha=0.8, label=f"Mín ({r_min})")

        fuera_x = [f for f, v in info["puntos"] if v > r_max or v < r_min]
        fuera_y = [v for _, v in info["puntos"] if v > r_max or v < r_min]
        if fuera_x:
            ax.scatter(fuera_x, fuera_y, color="#dc2626", s=18, zorder=5, label="Fuera de rango")

        ax.margins(y=0.15)
        ax.set_title(f"{nombre} [{unidad}]", fontsize=9, fontweight="bold", loc="left", pad=22)
        ax.grid(True, linestyle=":", alpha=0.5)
        ax.tick_params(axis="both", labelsize=7.5)
        ax.xaxis.set_major_formatter(mdates.DateFormatter("%d/%m %H:%M"))

        ax.legend(
            loc="lower right",
            bbox_to_anchor=(1.0, 1.03),
            fontsize=7,
            ncol=4,
            frameon=True,
            facecolor="#ffffff",
            edgecolor="#d1d5db",
        )

    plt.tight_layout()
    buf = io.BytesIO()
    plt.savefig(buf, format="png")
    plt.close(fig)
    buf.seek(0)
    return buf


def _obtener_resumen_bloques_15m(
    cursor: sqlite3.Cursor,
    parcela_id: int,
    rangos_bd: dict[str, tuple[float, float]],
    fecha_inicio: str,
    fecha_fin: str,
    limite_bloques: int = 36,
) -> list[dict[str, Any]]:
    condiciones_fecha, params_fecha = _construir_filtro_fechas(fecha_inicio, fecha_fin)
    where_sql = " AND ".join(["sensor_id LIKE ?", *condiciones_fecha])

    avg_cols = ", ".join(f"AVG(CASE WHEN sensor_id = ? THEN value END)" for _ in METRICAS_INFORME)
    query = f"""
        SELECT
            (CAST(strftime('%s', timestamp) AS INTEGER) / 900) AS bucket_15m,
            datetime((CAST(strftime('%s', timestamp) AS INTEGER) / 900) * 900, 'unixepoch', 'localtime') AS inicio_bloque,
            {avg_cols},
            COUNT(*) AS total_muestras
        FROM sensor_data
        WHERE {where_sql} AND strftime('%s', timestamp) IS NOT NULL
        GROUP BY bucket_15m
        ORDER BY bucket_15m DESC
        LIMIT ?
    """

    sensor_ids = [f"p{parcela_id}_{m[0]}" for m in METRICAS_INFORME]
    cursor.execute(query, tuple([*sensor_ids, f"p{parcela_id}_%", *params_fecha, limite_bloques]))
    filas = cursor.fetchall()

    bloques_procesados: list[dict[str, Any]] = []

    for fila in filas:
        inicio_bloque = fila[1]
        n_muestras = fila[-1]

        try:
            etiqueta_tramo = datetime.strptime(str(inicio_bloque), "%Y-%m-%d %H:%M:%S").strftime("%d/%m %H:%M")
        except ValueError:
            etiqueta_tramo = str(inicio_bloque)[:16]

        desviaciones: list[str] = []
        bloque: dict[str, Any] = {"tramo": etiqueta_tramo, "muestras": str(n_muestras)}

        for idx, (clave, _, _, _, _, _, _, _, decimales, etiq_corta) in enumerate(METRICAS_INFORME):
            val_raw = fila[idx + 2]
            if val_raw is None:
                bloque[clave] = "--"
                continue

            val = float(val_raw)
            bloque[clave] = f"{val:.{decimales}f}"
            r_min, r_max = rangos_bd[clave]
            if val > r_max:
                desviaciones.append(f"{etiq_corta} alta")
            elif val < r_min:
                desviaciones.append(f"{etiq_corta} baja")

        bloque["estado"] = ", ".join(desviaciones[:2]) if desviaciones else "Óptimo"
        bloque["es_alerta"] = bool(desviaciones)
        bloques_procesados.append(bloque)

    return bloques_procesados


def generar_informe_parcela_pdf(
    ruta_db: str,
    parcela_id: int,
    nombre_parcela: str,
    usuario: str = "Operador",
    fecha_inicio: str = "",
    fecha_fin: str = "",
) -> bytes:
    with sqlite3.connect(ruta_db) as conexion:
        cursor = conexion.cursor()
        ubicacion, cultivo, superficie, en_mantenimiento, notas_campo, rangos_bd = (
            _obtener_metadatos_y_rangos(cursor, parcela_id)
        )

        resumen_metricas: list[dict[str, str]] = []
        series_graficas: dict[str, dict[str, Any]] = {}
        incidencias_detectadas: list[list[str]] = []
        observaciones_auto: list[str] = []

        total_lecturas_global = 0
        total_excesos_global = 0
        sensores_optimos = 0

        condiciones_fecha, params_fecha = _construir_filtro_fechas(fecha_inicio, fecha_fin)
        where_sensor = " AND ".join(["sensor_id = ?", *condiciones_fecha])

        for clave, nombre, unidad, _, _, def_min, def_max, _, _, _ in METRICAS_INFORME:
            sensor_id = f"p{parcela_id}_{clave}"
            r_min, r_max = rangos_bd.get(clave, (def_min, def_max))

            cursor.execute(
                f"SELECT timestamp, value FROM sensor_data WHERE {where_sensor} ORDER BY id ASC",
                tuple([sensor_id, *params_fecha]),
            )
            filas = cursor.fetchall()

            if filas:
                valores = [float(f[1]) for f in filas if f[1] is not None]
                n_vals = len(valores)
                actual = valores[-1]
                min_v = min(valores)
                max_v = max(valores)
                avg_v = sum(valores) / n_vals
                fuera_rango = sum(1 for v in valores if v > r_max or v < r_min)
                pct_optimo = ((n_vals - fuera_rango) / n_vals) * 100.0

                total_lecturas_global += n_vals
                total_excesos_global += fuera_rango

                if actual > r_max:
                    estado_actual = "CRÍTICO ALTO"
                elif actual < r_min:
                    estado_actual = "CRÍTICO BAJO"
                else:
                    estado_actual = "ÓPTIMO"
                    sensores_optimos += 1

                if fuera_rango > 0:
                    observaciones_auto.append(
                        f"- {nombre}: {fuera_rango} lecturas fuera de rango ({r_min} - {r_max} {unidad}); "
                        f"pico registrado en {max_v:.1f} {unidad} y mínimo en {min_v:.1f} {unidad}."
                    )

                paso = max(1, len(filas) // 120)
                puntos_dt = []
                for ts_raw, val_raw in filas[::paso]:
                    if val_raw is None:
                        continue
                    try:
                        dt = datetime.fromisoformat(str(ts_raw).replace("Z", "+00:00")).replace(tzinfo=None)
                        puntos_dt.append((dt, float(val_raw)))
                    except ValueError:
                        continue

                series_graficas[clave] = {"puntos": puntos_dt, "r_min": r_min, "r_max": r_max}

                if len(incidencias_detectadas) < 15:
                    for ts_raw, val_raw in reversed(filas):
                        if val_raw is None:
                            continue
                        v_f = float(val_raw)
                        if v_f > r_max or v_f < r_min:
                            motivo = f"Sobre máximo ({r_max})" if v_f > r_max else f"Bajo mínimo ({r_min})"
                            incidencias_detectadas.append([
                                str(ts_raw)[:19].replace("T", " "),
                                nombre,
                                f"{v_f:.2f} {unidad}",
                                motivo,
                            ])
                            if len(incidencias_detectadas) >= 15:
                                break
            else:
                actual = min_v = max_v = avg_v = None
                fuera_rango = 0
                pct_optimo = 0.0
                estado_actual = "SIN DATOS"

            resumen_metricas.append({
                "nombre": nombre,
                "unidad": unidad,
                "rango": f"{r_min} - {r_max}",
                "actual": f"{actual:.1f}" if actual is not None else "--",
                "min": f"{min_v:.1f}" if min_v is not None else "--",
                "avg": f"{avg_v:.1f}" if avg_v is not None else "--",
                "max": f"{max_v:.1f}" if max_v is not None else "--",
                "pct_ok": f"{pct_optimo:.0f}%" if actual is not None else "--",
                "excesos": str(fuera_rango),
                "estado": estado_actual,
            })

        bloques_15m = _obtener_resumen_bloques_15m(
            cursor=cursor,
            parcela_id=parcela_id,
            rangos_bd=rangos_bd,
            fecha_inicio=fecha_inicio,
            fecha_fin=fecha_fin,
            limite_bloques=36,
        )

    cumplimiento_global = (
        ((total_lecturas_global - total_excesos_global) / total_lecturas_global) * 100.0
        if total_lecturas_global > 0
        else 100.0
    )

    # ==========================================================================
    # PÁGINA 1: FICHA EJECUTIVA + KPIs + APARTADO 1 COMPLETO
    # ==========================================================================
    pdf = InformeAgrotechPDF(nombre_parcela, ubicacion, usuario)
    pdf.alias_nb_pages()
    pdf.set_auto_page_break(auto=True, margin=18)
    pdf.add_page()

    periodo_str = f"{fecha_inicio or 'Inicio'} hasta {fecha_fin or 'Actualidad'}"
    estado_parcela_txt = "En mantenimiento" if en_mantenimiento == 1 else "Operativa"

    pdf.set_fill_color(240, 253, 244)
    pdf.set_draw_color(187, 247, 208)
    pdf.set_font("Helvetica", "B", 9)
    pdf.set_text_color(20, 83, 45)
    pdf.cell(62, 8.5, f"  Cultivo: {cultivo[:22]}", border=1, fill=True)
    pdf.cell(62, 8.5, f"  Superficie: {superficie}", border=1, fill=True)
    pdf.cell(62, 8.5, f"  Estado: {estado_parcela_txt}", border=1, fill=True, new_x="LMARGIN", new_y="NEXT")

    pdf.cell(93, 8.5, f"  Período: {periodo_str}", border=1, fill=True)
    pdf.cell(
        93,
        8.5,
        f"  Muestras analizadas: {total_lecturas_global} ({len(bloques_15m)} tramos de 15m)",
        border=1,
        fill=True,
        new_x="LMARGIN",
        new_y="NEXT",
    )
    pdf.ln(6)

    # 3 Tarjetas KPI Ejecutivas
    y_cards = pdf.get_y()
    card_w = 59.3
    gap = 4.0
    tarjetas = [
        ("CUMPLIMIENTO ÓPTIMO", f"{cumplimiento_global:.1f}%", "Lecturas dentro de umbral", (22, 101, 52), (240, 253, 244)),
        ("SENSORES EN RANGO", f"{sensores_optimos} / 5", "Estado actual de sensores", (30, 64, 175), (239, 246, 255)),
        (
            "ALERTAS EN PERÍODO",
            str(total_excesos_global),
            "Desviaciones detectadas",
            (185, 28, 28) if total_excesos_global > 0 else (22, 101, 52),
            (254, 242, 242) if total_excesos_global > 0 else (240, 253, 244),
        ),
    ]

    for idx, (titulo_c, valor_c, sub_c, col_txt, col_bg) in enumerate(tarjetas):
        x_c = 12 + idx * (card_w + gap)
        pdf.set_fill_color(*col_bg)
        pdf.set_draw_color(209, 213, 219)
        pdf.rect(x_c, y_cards, card_w, 22, "DF")

        pdf.set_xy(x_c, y_cards + 2.5)
        pdf.set_font("Helvetica", "B", 7.5)
        pdf.set_text_color(75, 85, 99)
        pdf.cell(card_w, 4, titulo_c, align="C")

        pdf.set_xy(x_c, y_cards + 7.5)
        pdf.set_font("Helvetica", "B", 14)
        pdf.set_text_color(*col_txt)
        pdf.cell(card_w, 7, valor_c, align="C")

        pdf.set_xy(x_c, y_cards + 15.5)
        pdf.set_font("Helvetica", "", 7.5)
        pdf.set_text_color(107, 114, 128)
        pdf.cell(card_w, 4, sub_c, align="C")

    pdf.set_y(y_cards + 29)

    # SECCIÓN 1: TABLA DE KPIs Y ESTADÍSTICAS AMPLIADA
    pdf.set_font("Helvetica", "B", 12)
    pdf.set_text_color(22, 101, 52)
    pdf.cell(0, 8, "1. Resumen Estadístico y Cumplimiento de Umbrales", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(1)

    headers = ["Parámetro", "Rango Óptimo", "Actual", "Mín", "Media", "Máx", "% Ópt.", "Alertas", "Estado"]
    anchos = [42, 25, 16, 15, 16, 15, 16, 15, 26]

    pdf.set_fill_color(22, 101, 52)
    pdf.set_text_color(255, 255, 255)
    pdf.set_font("Helvetica", "B", 8.5)
    for w, h in zip(anchos, headers):
        pdf.cell(w, 9.5, h, border=1, fill=True, align="C" if w < 40 else "L")
    pdf.ln()

    pdf.set_font("Helvetica", "", 8.5)
    for idx, item in enumerate(resumen_metricas):
        rellenar = idx % 2 == 1
        if rellenar:
            pdf.set_fill_color(248, 250, 252)

        pdf.set_text_color(31, 41, 55)
        valores_fila = [
            f" {item['nombre']} ({item['unidad']})",
            item["rango"],
            item["actual"],
            item["min"],
            item["avg"],
            item["max"],
            item["pct_ok"],
            item["excesos"],
        ]
        for col_i, val_celda in enumerate(valores_fila):
            pdf.cell(anchos[col_i], 10.5, val_celda, border=1, align="L" if col_i == 0 else "C", fill=rellenar)

        if "CRÍTICO" in item["estado"]:
            pdf.set_text_color(185, 28, 28)
            pdf.set_font("Helvetica", "B", 8)
        elif item["estado"] == "ÓPTIMO":
            pdf.set_text_color(21, 128, 61)
            pdf.set_font("Helvetica", "B", 8)
        else:
            pdf.set_text_color(107, 114, 128)
            pdf.set_font("Helvetica", "", 8)

        pdf.cell(anchos[8], 10.5, item["estado"], border=1, align="C", fill=rellenar)
        pdf.set_font("Helvetica", "", 8.5)
        pdf.ln()

    pdf.ln(7)

    # Sub-bloque de Diagnóstico Agronómico y Cuaderno de Campo
    pdf.set_font("Helvetica", "B", 10.5)
    pdf.set_text_color(22, 101, 52)
    pdf.cell(0, 7, "Síntesis Agronómica y Cuaderno de Campo", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(1)

    if observaciones_auto:
        texto_diagnostico = "Incidencias relevantes detectadas:\n" + "\n".join(observaciones_auto)
    else:
        texto_diagnostico = (
            "Comportamiento estable: todos los sensores se han mantenido dentro de los umbrales "
            "agronómicos configurados durante el período evaluado."
        )

    texto_notas = (
        f"\n\nNotas de campo registradas: {notas_campo}"
        if notas_campo
        else "\n\nNotas de campo registradas: Sin anotaciones manuales en la ficha de la parcela."
    )

    pdf.set_fill_color(249, 250, 251)
    pdf.set_draw_color(209, 213, 219)
    pdf.set_font("Helvetica", "", 8.5)
    pdf.set_text_color(55, 65, 81)
    pdf.multi_cell(0, 5.5, texto_diagnostico + texto_notas, border=1, fill=True, padding=4)

    # ==========================================================================
    # PÁGINA 2: EVOLUCIÓN HISTÓRICA POR SENSOR
    # ==========================================================================
    img_buf = _generar_panel_graficas(series_graficas)
    if img_buf:
        pdf.add_page()
        pdf.set_font("Helvetica", "B", 12)
        pdf.set_text_color(22, 101, 52)
        pdf.cell(0, 8, "2. Evolución Histórica por Sensor", new_x="LMARGIN", new_y="NEXT")
        pdf.ln(1)
        pdf.image(img_buf, x=12, w=186)

    # ==========================================================================
    # PÁGINA 3+: DESVIACIONES Y BLOQUES CONSOLIDADOS DE 15 MINUTOS
    # ==========================================================================
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 11.5)
    pdf.set_text_color(22, 101, 52)
    pdf.cell(0, 7, "3. Desviaciones de Rango Detectadas en el Período", new_x="LMARGIN", new_y="NEXT")

    if incidencias_detectadas:
        w_inc = [42, 52, 34, 58]
        h_inc = ["Fecha / Hora", "Sensor", "Valor Medido", "Motivo de Alerta"]
        pdf.set_fill_color(254, 226, 226)
        pdf.set_text_color(153, 27, 27)
        pdf.set_font("Helvetica", "B", 8.5)
        for w, h in zip(w_inc, h_inc):
            pdf.cell(w, 7, h, border=1, fill=True, align="C")
        pdf.ln()

        pdf.set_font("Helvetica", "", 8.5)
        pdf.set_text_color(31, 41, 55)
        for fila_inc in incidencias_detectadas:
            for col_i, valor in enumerate(fila_inc):
                pdf.cell(w_inc[col_i], 6.5, valor, border=1, align="L" if col_i == 1 else "C")
            pdf.ln()
    else:
        pdf.set_font("Helvetica", "I", 9)
        pdf.set_text_color(21, 128, 61)
        pdf.cell(
            0,
            7,
            "Todas las lecturas del período se mantuvieron dentro de los rangos óptimos.",
            new_x="LMARGIN",
            new_y="NEXT",
        )

    pdf.ln(6)

    pdf.set_font("Helvetica", "B", 11.5)
    pdf.set_text_color(22, 101, 52)
    pdf.cell(0, 7, "4. Historial Consolidado", new_x="LMARGIN", new_y="NEXT")

    pdf.set_font("Helvetica", "I", 8)
    pdf.set_text_color(107, 114, 128)
    pdf.cell(
        0,
        5,
        "Cada fila representa el promedio ponderado de las lecturas recibidas en intervalos de 15 minutos.",
        new_x="LMARGIN",
        new_y="NEXT",
    )
    pdf.ln(1)

    w_15m = [28, 22, 22, 21, 21, 18, 16, 38]
    h_15m = ["Tramo (15m)", "T.Amb (ºC)", "T.Suelo (ºC)", "Hum. (%)", "Lux (lx)", "pH", "Datos", "Diagnóstico"]

    def _dibujar_cabecera_15m():
        pdf.set_fill_color(22, 101, 52)
        pdf.set_text_color(255, 255, 255)
        pdf.set_font("Helvetica", "B", 8)
        for w, h in zip(w_15m, h_15m):
            pdf.cell(w, 7, h, border=1, fill=True, align="C")
        pdf.ln()

    if bloques_15m:
        _dibujar_cabecera_15m()
        claves_15m = ["tramo", "temp_amb", "temp_suelo", "humedad", "lux", "ph", "muestras"]
        for idx, b in enumerate(bloques_15m):
            if pdf.get_y() > 268:
                pdf.add_page()
                _dibujar_cabecera_15m()

            rellenar = idx % 2 == 1
            if rellenar:
                pdf.set_fill_color(248, 250, 252)

            pdf.set_font("Helvetica", "", 8)
            pdf.set_text_color(31, 41, 55)
            for col_i, clave_col in enumerate(claves_15m):
                pdf.cell(w_15m[col_i], 6.5, b[clave_col], border=1, align="C", fill=rellenar)

            pdf.set_text_color(185, 28, 28) if b["es_alerta"] else pdf.set_text_color(21, 128, 61)
            pdf.set_font("Helvetica", "B", 7.5)
            pdf.cell(w_15m[7], 6.5, b["estado"][:22], border=1, align="C", fill=rellenar)
            pdf.ln()
    else:
        pdf.set_font("Helvetica", "I", 9)
        pdf.set_text_color(107, 114, 128)
        pdf.cell(
            0,
            7,
            "No hay suficientes registros temporales en el rango seleccionado para agrupar por tramos.",
            new_x="LMARGIN",
            new_y="NEXT",
        )

    return bytes(pdf.output())