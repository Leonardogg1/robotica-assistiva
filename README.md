# Robótica Assistiva

Teleoperação do braço robótico Kinova Jaco 2 (`j2n6s300`) com a pulseira Myo,
usando ROS Noetic, Gazebo e MoveIt.

| Pasta | Conteúdo |
|---|---|
| `kinova-ros-robotica-assistiva/` | Driver e MoveIt da Kinova, leitura do Myo e controlador `Jaco_myo.py` |
| `robotica_assistiva_jm/` | Pacote ROS `jaco_myo`: cena com mesa e garrafa |
| `instalacao/` | Instalação do Ubuntu 20.04 com ROS no Windows, via WSL2 |

## Instalação no Windows

```powershell
powershell -ExecutionPolicy Bypass -File instalacao\instalar.ps1
```

## Simulação

Abra três terminais do Ubuntu com `wsl -d Robotica --cd ~` e rode um comando em cada:

```bash
roslaunch jaco_myo jaco.launch                               # 1. Gazebo
roslaunch j2n6s300_moveit_config j2n6s300_gazebo_demo.launch # 2. MoveIt, com o Gazebo já aberto
python3 ~/projeto/kinova-ros-robotica-assistiva/Jaco_myo.py  # 3. Myo, após "You can start planning now!"
```

O dongle do Myo precisa ser conectado ao Ubuntu pelo PowerShell do Windows:

```powershell
usbipd list                          # veja o BUSID do dispositivo 2458:0001
usbipd bind --busid <BUSID>          # só na primeira vez, como administrador
usbipd attach --wsl --busid <BUSID>  # sempre que reconectar o dongle
```

## Testes (sem ROS e sem robô)

```bash
cd kinova-ros-robotica-assistiva
python3 -m unittest discover -s tests -v
```

## Origem

Este repositório une, com o histórico completo:

- [Leonardogg1/kinova-ros-engg02](https://github.com/Leonardogg1/kinova-ros-engg02),
  derivado de [Kinovarobotics/kinova-ros](https://github.com/Kinovarobotics/kinova-ros)
- [JdeACosta/engg02_jm](https://github.com/JdeACosta/engg02_jm)

As licenças originais estão em cada pasta.
