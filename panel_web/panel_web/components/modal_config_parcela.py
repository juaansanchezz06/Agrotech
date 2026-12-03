import reflex as rx

try:
    from gestor_parcelas import GestorParcelasState
except ImportError:
    from ..gestor_parcelas import GestorParcelasState


def bloque_rango_sensor(
    titulo: str,
    val_min: str,
    campo_min: str,
    val_max: str,
    campo_max: str,
) -> rx.Component:
    return rx.vstack(
        rx.text(titulo, size="2", weight="medium", color="var(--gray-12)"),
        rx.hstack(
            rx.input(
                placeholder="Mín",
                value=val_min,
                on_change=lambda val: GestorParcelasState.set_campo(campo_min, val),
                size="2",
                variant="surface",
                width="100%",
            ),
            rx.input(
                placeholder="Máx",
                value=val_max,
                on_change=lambda val: GestorParcelasState.set_campo(campo_max, val),
                size="2",
                variant="surface",
                width="100%",
            ),
            spacing="2",
            width="100%",
        ),
        padding="0.75em",
        border_radius="10px",
        background_color="var(--gray-3)",
        border="1px solid var(--gray-4)",
        spacing="2",
        align="start",
        width="100%",
    )


def modal_configuracion_parcela() -> rx.Component:
    """Modal independiente para configurar los datos, rangos y mantenimiento de una parcela."""
    return rx.dialog.root(
        rx.dialog.content(
            rx.dialog.title(
                "Configurar Rangos y Ficha: Parcela #",
                GestorParcelasState.edit_id,
            ),
            rx.dialog.description(
                "Modifica los límites permitidos de cada sensor, el estado de mantenimiento o las notas.",
                size="2",
                margin_bottom="1em",
            ),
            rx.vstack(
                rx.grid(
                    rx.vstack(
                        rx.text("Nombre", size="2", weight="bold"),
                        rx.input(
                            value=GestorParcelasState.edit_nombre,
                            on_change=lambda val: GestorParcelasState.set_campo("edit_nombre", val),
                            width="100%",
                        ),
                        spacing="2",
                        align="start",
                    ),
                    rx.vstack(
                        rx.text("Ubicación / Sector", size="2", weight="bold"),
                        rx.input(
                            value=GestorParcelasState.edit_ubicacion,
                            on_change=lambda val: GestorParcelasState.set_campo("edit_ubicacion", val),
                            width="100%",
                        ),
                        spacing="2",
                        align="start",
                    ),
                    rx.vstack(
                        rx.text("Cultivo", size="2", weight="bold"),
                        rx.input(
                            value=GestorParcelasState.edit_cultivo,
                            on_change=lambda val: GestorParcelasState.set_campo("edit_cultivo", val),
                            width="100%",
                        ),
                        spacing="2",
                        align="start",
                    ),
                    rx.vstack(
                        rx.text("Superficie", size="2", weight="bold"),
                        rx.input(
                            placeholder="Ej. 2.4 ha",
                            value=GestorParcelasState.edit_superficie,
                            on_change=lambda val: GestorParcelasState.set_campo("edit_superficie", val),
                            width="100%",
                        ),
                        spacing="2",
                        align="start",
                    ),
                    columns="2",
                    spacing="3",
                    width="100%",
                ),
                rx.hstack(
                    rx.vstack(
                        rx.text("Modo mantenimiento", size="2", weight="bold"),
                        rx.text(
                            "Actívalo si se están realizando tareas técnicas en la parcela",
                            size="1",
                            color="var(--gray-11)",
                        ),
                        spacing="1",
                        align="start",
                    ),
                    rx.spacer(),
                    rx.switch(
                        checked=GestorParcelasState.edit_en_mantenimiento,
                        on_change=lambda val: GestorParcelasState.set_campo_bool("edit_en_mantenimiento", val),
                        color_scheme="amber",
                        cursor="pointer",
                    ),
                    width="100%",
                    padding="0.75em",
                    border_radius="10px",
                    background_color="var(--gray-3)",
                    align="center",
                ),
                rx.text("Límites permitidos por sensor (Mínimo y Máximo)", size="2", weight="bold"),
                rx.grid(
                    bloque_rango_sensor(
                        "Tª Ambiente (ºC)",
                        GestorParcelasState.edit_temp_amb_min,
                        "edit_temp_amb_min",
                        GestorParcelasState.edit_temp_amb_max,
                        "edit_temp_amb_max",
                    ),
                    bloque_rango_sensor(
                        "Tª Suelo (ºC)",
                        GestorParcelasState.edit_temp_suelo_min,
                        "edit_temp_suelo_min",
                        GestorParcelasState.edit_temp_suelo_max,
                        "edit_temp_suelo_max",
                    ),
                    bloque_rango_sensor(
                        "pH Suelo (pH)",
                        GestorParcelasState.edit_ph_min,
                        "edit_ph_min",
                        GestorParcelasState.edit_ph_max,
                        "edit_ph_max",
                    ),
                    bloque_rango_sensor(
                        "Luminosidad (lux)",
                        GestorParcelasState.edit_lux_min,
                        "edit_lux_min",
                        GestorParcelasState.edit_lux_max,
                        "edit_lux_max",
                    ),
                    bloque_rango_sensor(
                        "Humedad (%)",
                        GestorParcelasState.edit_humedad_min,
                        "edit_humedad_min",
                        GestorParcelasState.edit_humedad_max,
                        "edit_humedad_max",
                    ),
                    columns="2",
                    spacing="3",
                    width="100%",
                ),
                rx.vstack(
                    rx.text("Cuaderno de campo / Observaciones", size="2", weight="bold"),
                    rx.text_area(
                        placeholder="Anota tratamientos, riegos o incidencias...",
                        value=GestorParcelasState.edit_notas,
                        on_change=lambda val: GestorParcelasState.set_campo("edit_notas", val),
                        width="100%",
                        min_height="75px",
                    ),
                    width="100%",
                    spacing="2",
                    align="start",
                ),
                rx.hstack(
                    rx.button(
                        rx.icon("trash-2", size=15),
                        "Eliminar",
                        on_click=GestorParcelasState.eliminar_parcela_actual,
                        color_scheme="red",
                        variant="soft",
                        cursor="pointer",
                    ),
                    rx.spacer(),
                    rx.dialog.close(
                        rx.button("Cancelar", variant="soft", color_scheme="gray", cursor="pointer")
                    ),
                    rx.button(
                        "Guardar Cambios",
                        on_click=GestorParcelasState.guardar_ficha_parcela,
                        color_scheme="grass",
                        cursor="pointer",
                    ),
                    width="100%",
                    padding_top="0.5em",
                    align="center",
                ),
                spacing="3",
                width="100%",
            ),
            max_width="620px",
        ),
        open=GestorParcelasState.modal_abierto,
        on_open_change=lambda val: GestorParcelasState.set_campo_bool("modal_abierto", val),
    )