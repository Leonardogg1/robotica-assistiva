#!/usr/bin/env python3
"""Move o braço simulado com um registro do Myo, sem a pulseira.

Usa o mesmo JacoController do Jaco_myo.py. Com o Gazebo e o MoveIt abertos:
    python3 simular_myo.py [arquivo] [--amostras 25]

Cada linha do registro tem (w, x, y, z) (ax, ay, az). O script espera o fim de
cada movimento antes de seguir, então o trajeto é completo, mas não em tempo real.
"""
import argparse
import os
import re
import threading
import time

import rospy

import Jaco_myo

RAIZ = os.path.dirname(os.path.abspath(__file__))
REGISTRO = os.path.join(RAIZ, 'myo-raw', '14811 1425 2608 6344.txt')
PERIODO = 1 / 50.0  # Taxa nominal do IMU do Myo


def ler_registro(caminho):
    """Devolve [(quat, acc), ...]; ignora linhas sem os 7 números"""
    with open(caminho, encoding='utf-8') as f:
        linhas = [[int(n) for n in re.findall(r'-?\d+', linha)] for linha in f]
    return [(tuple(l[:4]), tuple(l[4:])) for l in linhas if len(l) == 7]


def main():
    parser = argparse.ArgumentParser(description='Move o braço simulado com um registro do Myo')
    parser.add_argument('arquivo', nargs='?', default=REGISTRO)
    parser.add_argument('--amostras', type=int, default=25, help='leituras do Myo por alvo')
    args = parser.parse_args(rospy.myargv()[1:])
    if args.amostras < 1:
        parser.error('--amostras deve ser pelo menos 1')
    leituras = ler_registro(args.arquivo)
    if len(leituras) < 2 * args.amostras:
        parser.error('registro curto demais: é preciso uma referência e ao menos um alvo')

    jaco = None
    try:
        jaco = Jaco_myo.JacoController()
        jaco.cont_imu = args.amostras

        # Avisa quando cada movimento termina
        terminou = threading.Event()
        resultados = []
        go_original = jaco.arm.go

        def go(*a, **k):
            ok = False
            try:
                ok = go_original(*a, **k)
                return ok
            finally:
                resultados.append(ok)
                terminou.set()

        jaco.arm.go = go

        total = len(leituras) // args.amostras - 1
        rospy.loginfo(f"{len(leituras)} leituras, {total} alvos")
        for i, (quat, acc) in enumerate(leituras, 1):
            if rospy.is_shutdown():
                break
            terminou.clear()
            jaco.imu_handler(quat, acc, (0, 0, 0))
            time.sleep(PERIODO)
            # A primeira leva só define a posição de referência do Myo
            if i % args.amostras or i == args.amostras:
                continue
            if not terminou.wait(60):
                raise RuntimeError('o movimento não terminou em 60 s')
            p = jaco.arm.get_current_pose().pose.position
            inicio = jaco.initial_position
            rospy.loginfo(f"Alvo {len(resultados)}/{total}: {'ok' if resultados[-1] else 'FALHOU'}, "
                          f"deslocamento X={100 * (p.x - inicio.x):+.1f} cm, "
                          f"Z={100 * (p.z - inicio.z):+.1f} cm")
        rospy.loginfo(f"Fim: {sum(map(bool, resultados))} de {total} movimentos concluídos")
    except (rospy.ROSInterruptException, KeyboardInterrupt):
        pass
    finally:
        if jaco is not None:
            jaco.parar()
        Jaco_myo.moveit_commander.roscpp_shutdown()


if __name__ == '__main__':
    main()
