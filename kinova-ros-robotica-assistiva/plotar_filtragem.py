#!/usr/bin/env python3
"""Gráfico 3D da direção do antebraço (Myo) com vários graus de filtragem.

    pip install numpy matplotlib plotly
    python plotar_filtragem.py

O filtro é uma média móvel centrada da direção, renormalizada para continuar
unitária. Ela usa leituras futuras: em tempo real, atrasaria (janela - 1) / 2
leituras. Grava resultados/filtragem_3d.png e .html (interativo).
"""
import os

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
import plotly.graph_objects as go

from plotar_trajetoria import AZUL, CINZA, SAIDA, TEXTO, VERDE, direcao, ler_quaternions, limites

JANELAS = [1, 5, 11, 21, 41, 81]  # Leituras; 1 = sem filtro
FUNDO = '#b4b4b4'
TAXA = 50.0  # Hz, nominal do IMU do Myo; o registro não guarda o tempo


def filtrar(d, janela):
    """Média móvel centrada; perto das pontas a janela encolhe por igual"""
    n, meia = len(d), janela // 2
    saida = np.empty_like(d)
    for i in range(n):
        m = min(meia, i, n - 1 - i)
        saida[i] = d[i - m:i + m + 1].mean(0)
    return saida / np.linalg.norm(saida, axis=1, keepdims=True)


def angulo(a, b):
    """Ângulo em graus entre vetores unitários; estável também para ângulos pequenos"""
    return np.degrees(2 * np.arcsin(np.clip(np.linalg.norm(a - b, axis=1) / 2, 0, 1)))


def main():
    d = direcao(ler_quaternions())
    lim = limites(d)
    niveis = []
    print('janela  atraso_ms  percurso_graus  desvio_medio  desvio_max')
    for j in JANELAS:
        f = filtrar(d, j)
        percurso, desvio = angulo(f[1:], f[:-1]).sum(), angulo(f, d)
        atraso = 1000 * (j - 1) / 2 / TAXA
        print(f'{j:6d}  {atraso:9.0f}  {percurso:14.1f}  {desvio.mean():12.2f}  {desvio.max():10.2f}')
        nome = 'Sem filtro' if j == 1 else f'Média de {j} leituras'
        niveis.append((nome, f, f'percurso {percurso:.0f}°, desvio máximo {desvio.max():.1f}°'.replace('.', ',')))

    # Imagem estática: um painel por grau de filtragem, todos na mesma escala
    plt.rcParams.update({'font.family': 'sans-serif', 'text.color': TEXTO,
                         'axes.labelcolor': CINZA, 'xtick.color': CINZA, 'ytick.color': CINZA})
    fig = plt.figure(figsize=(15, 10.5), facecolor='white')
    for n, (nome, f, resumo) in enumerate(niveis, 1):
        ax = fig.add_subplot(2, 3, n, projection='3d', computed_zorder=False)
        if n > 1:
            ax.plot(*d.T, color=FUNDO, lw=1, zorder=1)
        ax.plot(*f.T, color=AZUL, lw=2, zorder=2)
        for ponto, rotulo, marca in ((f[0], 'Início', 'o'), (f[-1], 'Fim', 's')):
            ax.scatter(*ponto, color=VERDE, marker=marca, s=60, edgecolor='white', depthshade=False, zorder=3)
            ax.text(*ponto, f'  {rotulo}', fontsize=10, zorder=4)
        ax.set(xlim=lim[0], ylim=lim[1], zlim=lim[2], xlabel='X', ylabel='Y', zlabel='Z (cima)')
        ax.set_box_aspect((1, 1, 1), zoom=0.92)
        ax.view_init(22, -60)
        ax.locator_params(nbins=4)
        for eixo in (ax.xaxis, ax.yaxis, ax.zaxis):
            eixo.set_pane_color((1, 1, 1, 0))
            eixo._axinfo['grid'].update(color='#e6e6e6', linewidth=0.8)
        ax.set_title(nome, fontsize=13, pad=16)
        ax.text2D(0.5, 1.0, resumo, transform=ax.transAxes, ha='center', fontsize=10, color=CINZA)
    fig.suptitle('Direção do antebraço (Myo) com graus crescentes de filtragem', fontsize=16, y=0.98)
    fig.legend(handles=[plt.Line2D([], [], color=AZUL, lw=2, label='Sinal filtrado'),
                        plt.Line2D([], [], color=FUNDO, lw=1, label='Sinal original')],
               loc='lower center', ncol=2, frameon=False, fontsize=11)
    fig.subplots_adjust(left=0.01, right=0.96, top=0.9, bottom=0.06, wspace=0.06, hspace=0.16)
    fig.savefig(os.path.join(SAIDA, 'filtragem_3d.png'), dpi=120)

    # Versão interativa: a barra escolhe o grau de filtragem
    leituras = [f'Leitura {i}' for i in range(1, len(d) + 1)]
    dica = '%{text}<br>X %{x:.2f}<br>Y %{y:.2f}<br>Z %{z:.2f}'
    inicial = 3
    html = go.Figure(go.Scatter3d(x=d[:, 0], y=d[:, 1], z=d[:, 2], mode='lines', name='Sinal original',
                                  line=dict(color=FUNDO, width=2), text=leituras,
                                  hovertemplate='Original, ' + dica + '<extra></extra>'))
    for n, (nome, f, _) in enumerate(niveis):
        html.add_trace(go.Scatter3d(x=f[:, 0], y=f[:, 1], z=f[:, 2], mode='lines', name=nome, visible=n == inicial,
                                    line=dict(color=AZUL, width=6), text=leituras,
                                    hovertemplate=nome + ', ' + dica + '<extra></extra>'))
    html.add_trace(go.Scatter3d(x=d[[0, -1], 0], y=d[[0, -1], 1], z=d[[0, -1], 2], mode='markers+text',
                                text=['Início', 'Fim'], textposition='top center', name='Início e fim',
                                marker=dict(color=VERDE, size=6, symbol=['circle', 'square']),
                                hovertemplate='%{text}<extra></extra>'))
    titulo = 'Direção do antebraço (Myo)<br><sup>{}: {}</sup>'
    passos = [dict(method='update', label='Sem filtro' if j == 1 else str(j),
                   args=[{'visible': [True] + [m == n for m in range(len(niveis))] + [True]},
                         {'title.text': titulo.format(nome, resumo)}])
              for n, (j, (nome, _, resumo)) in enumerate(zip(JANELAS, niveis))]
    eixo = dict(backgroundcolor='white', gridcolor='#e6e6e6')
    html.update_layout(title=titulo.format(niveis[inicial][0], niveis[inicial][2]), font=dict(color=TEXTO),
                       paper_bgcolor='white', legend=dict(x=0, y=1), margin=dict(t=80, b=20),
                       sliders=[dict(active=inicial, steps=passos, x=0.15, len=0.7,
                                     currentvalue=dict(prefix='Leituras na média: '))],
                       scene=dict(aspectmode='cube', camera_eye=dict(x=1.25, y=-1.85, z=0.85),
                                  xaxis=dict(title='X', range=lim[0], **eixo),
                                  yaxis=dict(title='Y', range=lim[1], **eixo),
                                  zaxis=dict(title='Z (cima)', range=lim[2], **eixo)))
    html.write_html(os.path.join(SAIDA, 'filtragem_3d.html'), include_plotlyjs=True)


if __name__ == '__main__':
    main()
