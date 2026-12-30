#!/usr/bin/env python3
"""Gráfico 3D do registro do Myo e do caminho da garra na simulação.

    pip install numpy matplotlib plotly
    python plotar_trajetoria.py

Lê o registro do Myo e resultados/trajetoria_garra.csv (t, x, y, z em metros,
medidos no Gazebo) e grava resultados/trajetoria_3d.png e .html (interativo).
"""
import math
import os
import re

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
import plotly.graph_objects as go
from plotly.subplots import make_subplots

RAIZ = os.path.dirname(os.path.abspath(__file__))
REGISTRO = os.path.join(RAIZ, 'myo-raw', '14811 1425 2608 6344.txt')
SAIDA = os.path.join(RAIZ, 'resultados')
AMOSTRAS = 25  # Leituras por alvo, como em simular_myo.py
SENSIBILIDADE = 0.5  # Como em Jaco_myo.py
AZUL, LARANJA, VERDE = '#257de0', '#f47230', '#00b894'
TEXTO, CINZA = '#191919', '#666666'
TITULO_MYO = 'Direção do antebraço (Myo)'
TITULO_GARRA = 'Caminho da garra do robô (Gazebo)'


def ler_quaternions():
    with open(REGISTRO, encoding='utf-8') as f:
        linhas = [[int(n) for n in re.findall(r'-?\d+', linha)] for linha in f]
    return np.array([l[:4] for l in linhas if len(l) == 7]) / 16384.0


def direcao(q):
    """Vetor unitário do antebraço, com a mesma convenção do Jaco_myo.py"""
    w, x, y, z = q.T
    a = -1 / math.sqrt(2)
    return a * np.column_stack([
        1 - 2 * y**2 - 2 * z**2 + 2 * x * z + 2 * y * w,
        2 * x * y + 2 * z * w + 2 * y * z - 2 * x * w,
        2 * x * z - 2 * y * w + 1 - 2 * x**2 - 2 * y**2])


def deslocamentos(q, d):
    """Alvos em cm relativos ao início; Y fica fixo. Mesma conta de move_in_plane"""
    w, x, y, z = q.T
    yaw = np.arctan2(2 * (w * z + x * y), 1 - 2 * (y**2 + z**2))
    angulo = np.arccos(np.clip(-d[:, 2], -1, 1))
    i = np.arange(AMOSTRAS - 1, len(q), AMOSTRAS)
    dyaw = yaw[i] - yaw[i[0]]
    dyaw = np.arctan2(np.sin(dyaw), np.cos(dyaw))
    dx = np.clip(dyaw * SENSIBILIDADE, -0.5, 0.5)
    dz = np.clip(np.sin(angulo[i] - angulo[i[0]]) * SENSIBILIDADE, -0.5, 0.5)
    return 100 * np.column_stack([dx, 0 * dx, dz])[1:]


def limites(*conjuntos):
    """Mesmo tamanho nos três eixos, para não distorcer a trajetória"""
    p = np.vstack(conjuntos)
    centro, meio = (p.max(0) + p.min(0)) / 2, 0.55 * np.ptp(p, axis=0).max()
    return [(c - meio, c + meio) for c in centro]


def main():
    q = ler_quaternions()
    d = direcao(q)
    alvos = deslocamentos(q, d)
    csv = np.genfromtxt(os.path.join(SAIDA, 'trajetoria_garra.csv'), delimiter=',', names=True)
    garra = np.column_stack([csv['x'], csv['y'], csv['z']])
    garra = 100 * (garra - garra[0])
    paineis = [(TITULO_MYO, d, None, ('X', 'Y', 'Z (cima)')),
               (TITULO_GARRA, garra, alvos, ('X (cm)', 'Y (cm)', 'Z (cm, cima)'))]

    # Imagem estática
    plt.rcParams.update({'font.family': 'sans-serif', 'text.color': TEXTO,
                         'axes.labelcolor': CINZA, 'xtick.color': CINZA, 'ytick.color': CINZA})
    fig = plt.figure(figsize=(14, 7.2), facecolor='white')
    for n, (titulo, p, pedidos, eixos) in enumerate(paineis, 1):
        ax = fig.add_subplot(1, 2, n, projection='3d')
        lim = limites(p) if pedidos is None else limites(p, pedidos)
        ax.plot(*p.T, color=AZUL, lw=2, label='Trajetória')
        ax.plot(p[:, 0], p[:, 1], lim[2][0], color='#c8c8c8', lw=1, label='Sombra no plano XY')
        if pedidos is not None:
            ax.scatter(*pedidos.T, color=LARANJA, s=40, edgecolor='white', depthshade=False,
                       label='Alvos pedidos pelo Myo')
        for ponto, nome, marca in ((p[0], 'Início', 'o'), (p[-1], 'Fim', 's')):
            ax.scatter(*ponto, color=VERDE, marker=marca, s=80, edgecolor='white',
                       depthshade=False, label=nome, zorder=10)
            ax.text(*ponto, f'  {nome}', fontsize=11, zorder=11)
        ax.set(xlim=lim[0], ylim=lim[1], zlim=lim[2], xlabel=eixos[0], ylabel=eixos[1], zlabel=eixos[2])
        ax.set_box_aspect((1, 1, 1), zoom=0.9)
        ax.view_init(22, -60)
        ax.locator_params(nbins=5)
        for eixo in (ax.xaxis, ax.yaxis, ax.zaxis):
            eixo.set_pane_color((1, 1, 1, 0))
            eixo._axinfo['grid'].update(color='#e6e6e6', linewidth=0.8)
        ax.set_title(titulo, fontsize=14, pad=4)
        ax.legend(loc='upper center', bbox_to_anchor=(0.5, -0.04), ncol=3, frameon=False, fontsize=10)
    fig.subplots_adjust(left=0.02, right=0.96, top=0.93, bottom=0.14, wspace=0.08)
    fig.savefig(os.path.join(SAIDA, 'trajetoria_3d.png'), dpi=130)

    # Versão interativa
    html = make_subplots(1, 2, specs=[[{'type': 'scene'}] * 2], subplot_titles=[TITULO_MYO, TITULO_GARRA])
    for n, (titulo, p, pedidos, eixos) in enumerate(paineis, 1):
        casas = '.2f' if pedidos is None else '.1f'
        dica = f'X %{{x:{casas}}}<br>Y %{{y:{casas}}}<br>Z %{{z:{casas}}}'
        # O tempo do Myo não foi gravado; só a ordem das leituras é conhecida
        rotulo = ([f'Leitura {i}' for i in range(1, len(p) + 1)] if pedidos is None
                  else [f'{t:.1f} s' for t in csv['t'] - csv['t'][0]])
        comum = dict(col=n, row=1)
        html.add_trace(go.Scatter3d(x=p[:, 0], y=p[:, 1], z=p[:, 2], mode='lines', name='Trajetória',
                                    line=dict(color=AZUL, width=5), text=rotulo, legendgroup='t',
                                    showlegend=n == 1, hovertemplate='%{text}<br>' + dica + '<extra></extra>'), **comum)
        if pedidos is not None:
            html.add_trace(go.Scatter3d(x=pedidos[:, 0], y=pedidos[:, 1], z=pedidos[:, 2], mode='markers',
                                        name='Alvos pedidos pelo Myo', marker=dict(color=LARANJA, size=5),
                                        text=[f'Alvo {i}' for i in range(1, len(pedidos) + 1)],
                                        hovertemplate='%{text}<br>' + dica + '<extra></extra>'), **comum)
        html.add_trace(go.Scatter3d(x=p[[0, -1], 0], y=p[[0, -1], 1], z=p[[0, -1], 2], mode='markers+text',
                                    text=['Início', 'Fim'], textposition='top center', name='Início e fim',
                                    marker=dict(color=VERDE, size=7, symbol=['circle', 'square']),
                                    legendgroup='i', showlegend=n == 1,
                                    hovertemplate='%{text}<br>' + dica + '<extra></extra>'), **comum)
        lim = limites(p) if pedidos is None else limites(p, pedidos)
        html.update_scenes(aspectmode='cube', camera_eye=dict(x=1.1, y=-1.7, z=0.8),
                           **{f'{e}axis': dict(title=t, range=l, backgroundcolor='white', gridcolor='#e6e6e6')
                              for e, t, l in zip('xyz', eixos, lim)}, row=1, col=n)
    html.update_layout(title='Registro do Myo e resposta do braço simulado', font=dict(color=TEXTO),
                       paper_bgcolor='white', legend=dict(orientation='h', y=-0.02))
    html.write_html(os.path.join(SAIDA, 'trajetoria_3d.html'), include_plotlyjs=True)

    print('leituras', len(q), '| pontos da garra', len(garra), '| alvos', len(alvos))
    print('último alvo', alvos[-1].round(1), 'fim da garra', garra[-1].round(1),
          'faixa', garra.min(0).round(1), garra.max(0).round(1))


if __name__ == '__main__':
    main()
