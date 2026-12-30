"""Testes do Jaco_myo.py sem ROS, MoveIt, Myo ou robô.

Os módulos externos são trocados por substitutos simples. Os dados do IMU vêm
do registro real em myo-raw/. Para rodar, na raiz do repositório:

    python3 -m unittest discover -s tests -v
"""
import math
import os
import re
import sys
import threading
import time
import types
import unittest
from unittest import mock

import numpy as np

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REGISTRO = os.path.join(RAIZ, 'myo-raw', '14811 1425 2608 6344.txt')
POSICAO_ROBO = (0.3, -0.2, 0.5)
ORIENTACAO_ROBO = (0.1, 0.7, 0.1, 0.7)


class Vetor:
    def __init__(self, x=0.0, y=0.0, z=0.0, w=0.0):
        self.x, self.y, self.z, self.w = x, y, z, w


class Pose:
    def __init__(self):
        self.position = Vetor()
        self.orientation = Vetor()


class ROSException(Exception):
    pass


class ROSInterruptException(ROSException):
    pass


def instalar_substitutos():
    rospy = mock.MagicMock(name='rospy')
    rospy.ROSException = ROSException
    rospy.ROSInterruptException = ROSInterruptException
    ports = types.SimpleNamespace(comports=lambda: [])
    sys.modules.update({
        'rospy': rospy,
        'moveit_commander': mock.MagicMock(name='moveit_commander'),
        'geometry_msgs': types.ModuleType('geometry_msgs'),
        'geometry_msgs.msg': types.SimpleNamespace(Pose=Pose),
        'sensor_msgs': types.ModuleType('sensor_msgs'),
        'sensor_msgs.msg': types.SimpleNamespace(JointState=object),
        'serial': mock.MagicMock(name='serial'),
        'serial.tools': types.ModuleType('serial.tools'),
        'serial.tools.list_ports': ports,
    })


instalar_substitutos()
sys.path.insert(0, RAIZ)
import Jaco_myo  # noqa: E402
from Jaco_myo import MyoPose  # noqa: E402


def quat_myo(eixo, graus):
    """Quaternion inteiro (w, x, y, z), como o Myo envia."""
    meio = math.radians(graus) / 2
    partes = [math.cos(meio)] + [math.sin(meio) * e for e in eixo]
    return tuple(int(round(p * 16384)) for p in partes)


def ler_registro():
    with open(REGISTRO, encoding='utf-8') as f:
        linhas = [[int(n) for n in re.findall(r'-?\d+', linha)] for linha in f]
    return [l for l in linhas if len(l) == 7]


def esperar(condicao, prazo=2.0):
    fim = time.time() + prazo
    while time.time() < fim:
        if condicao():
            return True
        time.sleep(0.005)
    return False


class Base(unittest.TestCase):
    def setUp(self):
        self.arm = mock.MagicMock(name='arm')
        self.gripper = mock.MagicMock(name='gripper')
        self.arm.get_current_pose.return_value = self.pose_robo(POSICAO_ROBO)

        self.moveit = Jaco_myo.moveit_commander
        self.moveit.reset_mock()
        self.moveit.MoveGroupCommander.side_effect = (
            lambda nome, **_: self.arm if nome == 'arm' else self.gripper)

        self.rospy = Jaco_myo.rospy
        self.rospy.reset_mock()
        self.rospy.is_shutdown.side_effect = None
        self.rospy.is_shutdown.return_value = False
        self.rospy.wait_for_message.side_effect = None

        argv = mock.patch.object(sys, 'argv', ['Jaco_myo.py'])
        argv.start()
        self.addCleanup(argv.stop)

    @staticmethod
    def pose_robo(posicao):
        pose = Pose()
        pose.position = Vetor(*posicao)
        pose.orientation = Vetor(*ORIENTACAO_ROBO)
        return types.SimpleNamespace(pose=pose)

    def criar(self):
        jaco = Jaco_myo.JacoController()
        self.addCleanup(jaco.parar)
        return jaco

    def alvo_para(self, inicial, final):
        """Alvo enviado ao MoveIt quando o Myo vai de `inicial` a `final`."""
        jaco = self.criar()
        for quat in (inicial, final):
            for _ in range(jaco.cont_imu):
                jaco.imu_handler(quat, (0, 0, 2048), (0, 0, 0))
        self.assertTrue(esperar(lambda: self.arm.go.called), 'nenhum movimento pedido')
        return self.arm.set_pose_target.call_args[0][0]


class TesteOrientacaoDoMyo(Base):
    def test_yaw_move_apenas_em_x(self):
        alvo = self.alvo_para(quat_myo((0, 0, 1), 0), quat_myo((0, 0, 1), 30))
        self.assertAlmostEqual(alvo.position.x, 0.3 + math.radians(30) * 0.5, places=3)
        self.assertAlmostEqual(alvo.position.y, -0.2)
        self.assertAlmostEqual(alvo.position.z, 0.5, places=3)

    def test_pitch_move_apenas_em_z(self):
        alvo = self.alvo_para(quat_myo((0, 1, 0), 0), quat_myo((0, 1, 0), 30))
        self.assertAlmostEqual(alvo.position.x, 0.3, places=3)
        self.assertAlmostEqual(alvo.position.z, 0.5 + math.sin(math.radians(30)) * 0.5, places=3)

    def test_yaw_nao_salta_ao_cruzar_180(self):
        alvo = self.alvo_para(quat_myo((0, 0, 1), 170), quat_myo((0, 0, 1), 190))
        self.assertAlmostEqual(alvo.position.x, 0.3 + math.radians(20) * 0.5, places=3)

    def test_alvo_mantem_orientacao_inicial_do_robo(self):
        alvo = self.alvo_para(quat_myo((1, 0, 0), 40), quat_myo((1, 0, 0), 60))
        o = alvo.orientation
        self.assertEqual((o.x, o.y, o.z, o.w), ORIENTACAO_ROBO)


class TesteAnguloDoCotovelo(Base):
    def test_acompanha_o_pitch_sem_saturar(self):
        jaco = self.criar()
        for graus in range(-40, 131, 10):
            quat = [q / 16384.0 for q in quat_myo((0, 1, 0), graus)]
            obtido = math.degrees(jaco.calculate_elbow_angle(quat))
            self.assertAlmostEqual(obtido, 45 + graus, delta=0.1)


class TesteRegistroReal(Base):
    def test_quaternion_do_myo_comeca_por_w(self):
        # Na ordem certa, a aceleração no referencial global é a gravidade em +Z
        mundo = []
        for w, x, y, z, *acc in ler_registro():
            v = np.array([x, y, z]) / 16384.0
            a = np.array(acc) / 2048.0
            uv = np.cross(v, a)
            mundo.append(a + 2 * (w / 16384.0) * uv + 2 * np.cross(v, uv))
        media = np.mean(mundo, axis=0)
        np.testing.assert_allclose(media, [0, 0, 1], atol=0.1)

    def test_angulo_varia_nos_dados_reais(self):
        jaco = self.criar()
        angulos = [math.degrees(jaco.calculate_elbow_angle([q / 16384.0 for q in l[:4]]))
                   for l in ler_registro()]
        self.assertGreater(len(angulos), 300)
        self.assertGreater(min(angulos), 1)
        self.assertLess(max(angulos), 179)
        self.assertGreater(max(angulos) - min(angulos), 5)


class TesteGripper(Base):
    def test_um_evento_basta(self):
        for gesto, alvo in ((MyoPose.FIST, 'Close'), (MyoPose.FINGERS_SPREAD, 'Open')):
            with self.subTest(gesto=gesto):
                self.gripper.reset_mock()
                self.criar().acao_gripper(gesto)
                self.assertTrue(esperar(lambda: self.gripper.go.called))
                self.gripper.set_named_target.assert_called_once_with(alvo)

    def test_outros_gestos_sao_ignorados(self):
        jaco = self.criar()
        for gesto in (MyoPose.REST, MyoPose.WAVE_IN, MyoPose.WAVE_OUT, MyoPose.UNKNOWN):
            jaco.acao_gripper(gesto)
        time.sleep(0.05)
        self.gripper.go.assert_not_called()


class TesteAtraso(Base):
    def test_movimento_nao_bloqueia_e_so_o_ultimo_alvo_e_executado(self):
        liberar = threading.Event()
        self.addCleanup(liberar.set)
        self.arm.go.side_effect = lambda wait: liberar.wait(5)
        jaco = self.criar()

        def enviar(graus):
            for _ in range(jaco.cont_imu):
                jaco.imu_handler(quat_myo((0, 0, 1), graus), (0, 0, 2048), (0, 0, 0))

        enviar(0)
        enviar(10)
        self.assertTrue(esperar(lambda: self.arm.go.call_count == 1))
        inicio = time.time()
        for graus in (20, 30, 40):
            enviar(graus)
        self.assertLess(time.time() - inicio, 1.0)
        self.assertEqual(self.arm.go.call_count, 1)

        liberar.set()
        self.assertTrue(esperar(lambda: self.arm.go.call_count == 2))
        time.sleep(0.05)
        self.assertEqual(self.arm.go.call_count, 2)
        alvo = self.arm.set_pose_target.call_args[0][0]
        self.assertAlmostEqual(alvo.position.x, 0.3 + math.radians(40) * 0.5, places=3)

    def test_laco_principal_le_sem_pausas(self):
        myo = mock.MagicMock()
        self.rospy.is_shutdown.side_effect = lambda: myo.run.call_count >= 200
        with mock.patch.object(Jaco_myo, 'MyoRaw', return_value=myo):
            Jaco_myo.main()
        self.assertEqual(myo.run.call_count, 200)
        self.rospy.Rate.assert_not_called()

    def test_perda_do_myo_para_o_robo(self):
        myo = mock.MagicMock()
        myo.run.side_effect = OSError('dongle removido')
        with mock.patch.object(Jaco_myo, 'MyoRaw', return_value=myo):
            Jaco_myo.main()
        self.arm.stop.assert_called_once()
        self.moveit.roscpp_shutdown.assert_called_once()


class TesteEstadoInicial(Base):
    def test_gazebo_recebe_remapeamento(self):
        self.criar()
        argv = self.moveit.roscpp_initialize.call_args[0][0]
        self.assertIn('joint_states:=/j2n6s300/joint_states', argv)
        self.assertEqual(self.rospy.wait_for_message.call_args[0][0], '/j2n6s300/joint_states')

    def test_remapeamento_do_usuario_prevalece(self):
        topico = '/j2n6s300_driver/out/joint_state'
        with mock.patch.object(sys, 'argv', ['Jaco_myo.py', 'joint_states:=' + topico]):
            self.criar()
        argv = self.moveit.roscpp_initialize.call_args[0][0]
        self.assertEqual(argv, ['Jaco_myo.py', 'joint_states:=' + topico])
        self.assertEqual(self.rospy.wait_for_message.call_args[0][0], topico)

    def test_sem_joint_states_nao_inicia(self):
        self.rospy.wait_for_message.side_effect = ROSException('timeout')
        with self.assertRaises(RuntimeError):
            Jaco_myo.JacoController()

    def test_pose_falsa_na_origem_e_descartada(self):
        self.arm.get_current_pose.side_effect = [
            self.pose_robo((0.0, 0.0, 0.0)), self.pose_robo(POSICAO_ROBO)]
        jaco = self.criar()
        self.assertEqual(jaco.initial_position.x, 0.3)


if __name__ == '__main__':
    unittest.main()
