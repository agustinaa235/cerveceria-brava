"""Gráficos con la identidad de Cervecería Brava. Ámbar destaca el dato clave; el resto va en gris."""
from __future__ import annotations

import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.colors import LinearSegmentedColormap

from brava import constants as c

GRIS = "#C4BFBA"
ESCALA_AMBAR = LinearSegmentedColormap.from_list("brava", [c.CREMA, "#F3B664", c.AMBAR, "#7C3F04"])


def numero(valor: float, decimales: int = 0) -> str:
    """Formato argentino: 1.234,5"""
    return f"{valor:,.{decimales}f}".translate(str.maketrans(",.", ".,"))


def millones(valor: float) -> str:
    return f"${numero(valor / 1e6, 1)} M"


def miles(valor: float) -> str:
    return f"${numero(valor / 1e3)} mil"


def aplicar_estilo() -> None:
    plt.rcParams.update({
        "figure.facecolor": "white", "axes.facecolor": "white", "figure.dpi": 110,
        "font.size": 10, "text.color": c.NEGRO_MALTA, "axes.labelcolor": c.PIZARRA,
        "xtick.color": c.PIZARRA, "ytick.color": c.NEGRO_MALTA, "axes.edgecolor": GRIS,
        "axes.spines.top": False, "axes.spines.right": False,
        "axes.titlelocation": "left", "axes.titleweight": "bold", "axes.titlesize": 12,
    })


def barras(serie: pd.Series, titulo: str, formato=numero, destacar: int = 1, ax=None):
    """Barras horizontales de mayor a menor, con las primeras `destacar` en ámbar."""
    serie = serie.sort_values(ascending=False)
    ax = ax or plt.subplots(figsize=(8, 0.5 * len(serie) + 1))[1]
    colores = [c.AMBAR if i < destacar else GRIS for i in range(len(serie))]
    marcas = ax.barh([str(i) for i in serie.index], serie, color=colores, height=0.6)
    ax.bar_label(marcas, [formato(v) for v in serie], padding=4)
    ax.invert_yaxis()
    ax.set_title(titulo, pad=12)
    ax.xaxis.set_visible(False)
    ax.spines[["bottom", "left"]].set_visible(False)
    ax.tick_params(length=0)
    ax.margins(x=0.14)
    return ax


def mapa_calor(tabla: pd.DataFrame, titulo: str, formato=numero, ax=None):
    ax = ax or plt.subplots(figsize=(9, 0.6 * len(tabla) + 1.4))[1]
    maximo = tabla.to_numpy().max()
    ax.pcolormesh(tabla, cmap=ESCALA_AMBAR, vmin=0, vmax=maximo, edgecolors="white", linewidth=2)
    for i, fila in enumerate(tabla.to_numpy()):
        for j, v in enumerate(fila):
            ax.text(j + .5, i + .5, formato(v), ha="center", va="center",
                    color="white" if v > maximo * .75 else c.NEGRO_MALTA)
    ax.set_xticks([i + .5 for i in range(tabla.shape[1])], tabla.columns)
    ax.set_yticks([i + .5 for i in range(len(tabla))], tabla.index)
    ax.invert_yaxis()
    ax.set_title(titulo, pad=12)
    ax.spines[:].set_visible(False)
    ax.tick_params(length=0)
    return ax


def lineas_por_panel(tabla: pd.DataFrame, titulo: str, destacar: str | None = None):
    """Un panel por columna, con el mismo eje vertical para poder compararlos."""
    fig, ejes = plt.subplots(1, tabla.shape[1], figsize=(12, 2.9), sharey=True, squeeze=False,
                            layout="constrained")
    for ax, col in zip(ejes[0], tabla.columns):
        ax.plot(tabla.index, tabla[col], color=c.AMBAR if col == destacar else c.PIZARRA, linewidth=2)
        ax.set_title(col, fontsize=10)
        ax.set_ylim(bottom=0)
        ax.grid(axis="y", color="#E7E5E4", linewidth=0.8)
        ax.set_xticks(tabla.index[::5], [f"{f:%d/%m}" for f in tabla.index[::5]])
        ax.tick_params(length=0)
        ax.spines["left"].set_visible(False)
    fig.suptitle(titulo, x=0.01, ha="left", fontweight="bold")
    return fig
