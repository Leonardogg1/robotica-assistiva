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
