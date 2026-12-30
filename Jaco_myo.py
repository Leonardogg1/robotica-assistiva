#!/usr/bin/env python3
import rospy
import sys
import os
import math
import time
import moveit_commander
from geometry_msgs.msg import Pose
import threading
import numpy as np
from sensor_msgs.msg import JointState

# Adiciona o caminho do myo-raw ao sistema
sys.path.append(os.path.join(os.path.dirname(__file__), 'myo-raw'))
from myo_raw import MyoRaw, Pose as MyoPose


def configurar_joint_states(argv, robot_type):
    """Devolve (argv, tópico) com o joint_states remapeado para o do robô.

    O MoveIt escuta /joint_states, mas o Gazebo publica em
    /<robô>/joint_states. No braço real, informe o tópico do driver:
        python3 Jaco_myo.py joint_states:=/j2n6s300_driver/out/joint_state
    """
    for arg in argv:
        nome, separador, topico = arg.partition(':=')
        if separador and nome.lstrip('/') == 'joint_states':
            return list(argv), topico
    topico = f'/{robot_type}/joint_states'
    return list(argv) + [f'joint_states:={topico}'], topico


class JacoController:
    def __init__(self, robot_type="j2n6s300"):
        # Inicializando o moveit
        self.conti = 0
        self.cont_imu = 100  # Amostras de IMU por alvo (~2 s a 50 Hz)
        
        # A leitura do Myo só deixa aqui o pedido mais recente; uma thread
        # separada executa os movimentos, que bloqueiam por segundos.
        self.cond = threading.Condition()
        self.alvo_pendente = None
        self.gesto_pendente = None
        self.encerrar = False
        self.thread_movimento = None
        
        # Corrige os warnings de configuração antes de inicializar
        self.fix_moveit_warnings()
        
        argv, self.topico_juntas = configurar_joint_states(sys.argv, robot_type)
        moveit_commander.roscpp_initialize(argv)
        rospy.init_node('jaco_controller')
        
        # Configurar tempo de espera mais longo para servidores
        rospy.sleep(3)
        
        # Setup do moveit
        try:
            self.robot = moveit_commander.RobotCommander()
            self.scene = moveit_commander.PlanningSceneInterface()
            self.arm = moveit_commander.MoveGroupCommander("arm", wait_for_servers=60.0)
            self.gripper = moveit_commander.MoveGroupCommander("gripper", wait_for_servers=60.0)
        except Exception as e:
            raise RuntimeError(f"Erro ao inicializar MoveIt: {e}") from e
        
        # Configuração
        self.arm.set_end_effector_link(f"{robot_type}_end_effector")
        self.arm.set_planning_time(10.0)  # Tempo maior para planejamento
        self.arm.set_goal_position_tolerance(0.05)  # 5cm
        self.arm.set_goal_orientation_tolerance(0.3)  # ~17 graus
        
        # Estado inicial
        self.initial_position = None
        self.initial_orientation = None  # Orientação inicial do robô
        self.initial_quat = None  # Orientação inicial do Myo (w, x, y, z)
        self.ref_angle = 0.0  # Ângulo de referência do cotovelo
        
        # Parâmetros do plano de movimento
        self.x_range = 0.5  # Alcance máximo em X (metros)
        self.z_range = 0.5  # Alcance máximo em Z (metros)
        self.sensitivity = 0.5  # Sensibilidade do movimento
        
        # Captura posição inicial
        self.capture_initial_position()
        
        self.thread_movimento = threading.Thread(target=self.executar_movimentos, daemon=True)
        self.thread_movimento.start()
        rospy.loginfo("Controlador do Jaco Iniciado")

    def fix_moveit_warnings(self):
        """Corrige avisos de configuração do MoveIt"""
        # Remove parâmetro obsoleto se existir
        if rospy.has_param('/robot_description_kinematics/arm/kinematics_solver_attempts'):
            rospy.delete_param('/robot_description_kinematics/arm/kinematics_solver_attempts')
            rospy.loginfo("Parâmetro obsoleto 'kinematics_solver_attempts' removido")
        
        # Configuração recomendada para evitar warnings
        rospy.set_param('/move_group/trajectory_execution/execution_duration_monitoring', False)
        rospy.loginfo("Configurações de warnings do MoveIt ajustadas")

    def capture_initial_position(self):
        """Captura a posição inicial com tratamento de erro robusto"""
        # Sem o estado das juntas o MoveIt devolve uma pose falsa na origem,
        # então não é seguro continuar.
        rospy.loginfo(f"Aguardando estado das juntas em {self.topico_juntas}...")
        try:
            rospy.wait_for_message(self.topico_juntas, JointState, timeout=20)
        except rospy.ROSException as e:
            raise RuntimeError(f"Nenhum estado das juntas em {self.topico_juntas}") from e
        
        for tentativa in range(1, 16):
            if rospy.is_shutdown():
                break
            try:
                pose = self.arm.get_current_pose().pose
                p = pose.position
                if (p.x, p.y, p.z) == (0.0, 0.0, 0.0):
                    raise ValueError("MoveIt ainda sem o estado do robô")
                self.initial_position = p
                self.initial_orientation = pose.orientation
                rospy.loginfo(f"Posição inicial: X={p.x:.2f}, Y={p.y:.2f}, Z={p.z:.2f}")
                return
            except Exception as e:
                rospy.logwarn(f"Falha ao capturar posição inicial (tentativa {tentativa}/15): {str(e)}")
                rospy.sleep(1)  # Espera mais tempo entre tentativas
        
        raise RuntimeError("Não foi possível capturar a posição inicial")

    def calculate_elbow_angle(self, quat):
        """Ângulo (rad) do antebraço com a vertical; quat em (w, x, y, z)"""
        # Extrai componentes do quaternion
        w, x, y, z = quat
        
        # Vetor de direção do antebraço (considerando Myo no antebraço)
        # Vetor padrão apontando para longe do cotovelo (direção da mão)
        # Precisa ser unitário: sem isso o arccos abaixo satura
        forearm_vector = np.array([-1, 0, -1]) / math.sqrt(2)
        
        # Matriz de rotação do quaternion
        rotation_matrix = np.array([
            [1 - 2*y**2 - 2*z**2, 2*x*y - 2*z*w, 2*x*z + 2*y*w],
            [2*x*y + 2*z*w, 1 - 2*x**2 - 2*z**2, 2*y*z - 2*x*w],
            [2*x*z - 2*y*w, 2*y*z + 2*x*w, 1 - 2*x**2 - 2*y**2]
        ])
        
        # Aplica rotação ao vetor
        rotated_vector = rotation_matrix.dot(forearm_vector)
        
        # Ângulo com a vertical (gravidade)
        vertical = np.array([0, 0, -1])  # Vetor vertical para baixo
        dot_product = np.dot(rotated_vector, vertical)
        angle = np.arccos(np.clip(dot_product, -1.0, 1.0))
        
        return angle
    
    def move_in_plane(self, quat):
        """Pede um alvo no plano fixo a partir da orientação do Myo (w, x, y, z)"""
        if self.initial_position is None:
            return
            
        self.conti += 1
        if self.conti < self.cont_imu:
            return
            
        self.conti = 0  # Reset do contador
        
        try:
            # Primeira execução: captura orientação inicial
            if self.initial_quat is None:
                self.initial_quat = quat
                self.ref_angle = self.calculate_elbow_angle(quat)
                rospy.loginfo(f"Ângulo de referência: {math.degrees(self.ref_angle):.1f}°")
                return
            
            # Calcula o ângulo atual do cotovelo
            current_angle = self.calculate_elbow_angle(quat)
            
            # Calcula diferença angular em relação à referência
            angle_diff = current_angle - self.ref_angle
            
            # Obtém yaw (rotação em z) da orientação atual
            # Usando uma abordagem simplificada para evitar problemas de singularidade
            w, x, y, z = quat
            siny_cosp = 2 * (w * z + x * y)
            cosy_cosp = 1 - 2 * (y * y + z * z)
            yaw = math.atan2(siny_cosp, cosy_cosp)
            
            # Obtém yaw da orientação inicial
            w0, x0, y0, z0 = self.initial_quat
            siny_cosp0 = 2 * (w0 * z0 + x0 * y0)
            cosy_cosp0 = 1 - 2 * (y0 * y0 + z0 * z0)
            init_yaw = math.atan2(siny_cosp0, cosy_cosp0)
            
            # Calcula diferença de yaw
            yaw_diff = yaw - init_yaw
            # Menor diferença, para não saltar ao cruzar +-180 graus
            yaw_diff = math.atan2(math.sin(yaw_diff), math.cos(yaw_diff))
            
            # Calcula variações de posição
            # Z: baseado na diferença angular do cotovelo
            delta_z = math.sin(angle_diff) * self.sensitivity
            
            # X: baseado na rotação do braço (yaw)
            delta_x = yaw_diff * self.sensitivity
            
            # Limita as variações aos limites definidos
            delta_z = max(-self.z_range, min(self.z_range, delta_z))
            delta_x = max(-self.x_range, min(self.x_range, delta_x))
            
            # Cria pose alvo
            target_pose = Pose()
            target_pose.position.x = self.initial_position.x + delta_x
            target_pose.position.y = self.initial_position.y  # Mantém Y fixo
            target_pose.position.z = self.initial_position.z + delta_z
            
            # Mantém a orientação inicial do robô (apenas posição muda)
            target_pose.orientation = self.initial_orientation
            
            # Substitui qualquer alvo anterior ainda não executado
            with self.cond:
                self.alvo_pendente = target_pose
                self.cond.notify()
                
        except Exception as e:
            rospy.logerr(f"Erro no movimento: {str(e)}")

    def acao_gripper(self, pose):
        """Pede a ação do gripper; o Myo envia um evento por mudança de gesto"""
        if pose not in (MyoPose.FIST, MyoPose.FINGERS_SPREAD):
            return
        with self.cond:
            self.gesto_pendente = pose
            self.cond.notify()

    def imu_handler(self, quat, acc, gyro):
        """Recebe o IMU do Myo, que envia o quaternion inteiro em (w, x, y, z)"""
        self.move_in_plane([q / 16384.0 for q in quat])

    def executar_movimentos(self):
        """Thread de movimento: executa sempre o pedido mais recente"""
        while True:
            with self.cond:
                self.cond.wait_for(lambda: self.encerrar or self.gesto_pendente is not None
                                   or self.alvo_pendente is not None)
                if self.encerrar:
                    return
                gesto, self.gesto_pendente = self.gesto_pendente, None
                alvo = None
                if gesto is None:
                    alvo, self.alvo_pendente = self.alvo_pendente, None
            
            try:
                if gesto is not None:
                    self.mover_gripper(gesto)
                else:
                    self.arm.set_pose_target(alvo)
                    if not self.arm.go(wait=True):
                        rospy.logwarn("Movimento falhou!")
            except Exception as e:
                rospy.logerr(f"Erro no movimento: {str(e)}")

    def mover_gripper(self, gesto):
        """Fecha com FIST e abre com FINGERS_SPREAD"""
        fechar = gesto == MyoPose.FIST
        self.gripper.set_named_target("Close" if fechar else "Open")
        if self.gripper.go(wait=True):
            rospy.loginfo("Gripper FECHADO" if fechar else "Gripper ABERTO")
        else:
            rospy.logwarn("Movimento do gripper falhou!")

    def parar(self):
        """Interrompe o movimento atual e encerra a thread"""
        with self.cond:
            self.encerrar = True
            self.cond.notify()
        if self.thread_movimento is not None:
            self.arm.stop()
            self.gripper.stop()
            self.thread_movimento.join(timeout=5)


def main():
    jaco = None
    myo = None
    try:
        # Inicializando o controlador do Jaco
        jaco = JacoController()
        
        # Inicializando o Myo
        myo = MyoRaw()
        myo.add_imu_handler(jaco.imu_handler)
        myo.add_pose_handler(jaco.acao_gripper)
        myo.connect()
        
        rospy.loginfo("Conectado ao Myo. Controle ativo.")
        
        # run() lê um pacote e já espera por ele; uma pausa extra aqui
        # acumularia atraso, pois chegam ~100 pacotes/s (IMU + EMG)
        while not rospy.is_shutdown():
            myo.run(0.02)
            
    except (rospy.ROSInterruptException, KeyboardInterrupt):
        pass
    except Exception as e:
        rospy.logerr(f"Erro fatal: {str(e)}")
    finally:
        # Para o robô primeiro: desconectar o Myo pode falhar
        try:
            if jaco is not None:
                jaco.parar()
            if myo is not None:
                myo.disconnect()
        finally:
            moveit_commander.roscpp_shutdown()
            rospy.loginfo("Programa encerrado.")


if __name__ == '__main__':
    main()
