#!/bin/bash
# Prepara o Ubuntu 20.04 (WSL2) com ROS Noetic, Gazebo e MoveIt.
# Rode pelo instalar.ps1. Pode ser executado de novo sem problema.
set -euo pipefail

USUARIO=jaco
CASA=/home/$USUARIO
PROJETO=$(cd "$(dirname "$0")/.." && pwd)
export DEBIAN_FRONTEND=noninteractive

[ "$(id -u)" = 0 ] || { echo "Rode como root (use o instalar.ps1)"; exit 1; }
. /etc/os-release
[ "$VERSION_CODENAME" = focal ] || { echo "Precisa ser Ubuntu 20.04"; exit 1; }

echo "== 1/5 Usuario e pasta do projeto"
id $USUARIO &>/dev/null || useradd -m -s /bin/bash -G sudo,dialout,plugdev,video $USUARIO
echo "$USUARIO ALL=(ALL) NOPASSWD:ALL" > /etc/sudoers.d/$USUARIO
chmod 440 /etc/sudoers.d/$USUARIO
# O caminho do Windows tem espaco e acento, que quebram o catkin.
# O projeto aparece tambem em ~/projeto, sem copia: sao os mesmos arquivos.
install -d -o $USUARIO -g $USUARIO $CASA/projeto $CASA/catkin_ws $CASA/catkin_ws/src
printf '#!/bin/bash\nmountpoint -q %q || mount --bind %q %q\n' \
    "$CASA/projeto" "$PROJETO" "$CASA/projeto" > /usr/local/sbin/montar-projeto
chmod 755 /usr/local/sbin/montar-projeto
cat > /etc/wsl.conf <<CONF
[user]
default=$USUARIO
[boot]
command=/usr/local/sbin/montar-projeto
CONF
/usr/local/sbin/montar-projeto

echo "== 2/5 Repositorio do ROS"
apt-get update -q
apt-get install -yq --no-install-recommends ca-certificates curl gnupg
curl -fsSL https://raw.githubusercontent.com/ros/rosdistro/master/ros.key \
    | gpg --dearmor --yes -o /usr/share/keyrings/ros.gpg
echo "deb [signed-by=/usr/share/keyrings/ros.gpg] http://packages.ros.org/ros/ubuntu focal main" \
    > /etc/apt/sources.list.d/ros.list
apt-get update -q

echo "== 3/5 Pacotes (ROS, Gazebo, MoveIt, Python)"
apt-get install -yq --no-install-recommends \
    build-essential git nano usbutils mesa-utils x11-apps \
    python-is-python3 python3-rosdep python3-serial python3-numpy \
    python3-scipy python3-matplotlib python3-tk python3-sklearn python3-pygame \
    ros-noetic-ros-base ros-noetic-xacro ros-noetic-rviz ros-noetic-rqt-gui \
    ros-noetic-joint-state-publisher ros-noetic-robot-state-publisher \
    ros-noetic-gazebo-ros ros-noetic-gazebo-ros-control ros-noetic-gazebo-plugins \
    ros-noetic-moveit ros-noetic-tf-conversions ros-noetic-eigen-conversions \
    ros-noetic-controller-manager ros-noetic-ros-control ros-noetic-ros-controllers \
    ros-noetic-trac-ik ros-noetic-trac-ik-kinematics-plugin
apt-get clean

echo "== 4/5 Dependencias declaradas pelos pacotes"
for nome in kinova-ros-robotica-assistiva robotica_assistiva_jm; do
    ln -sfn $CASA/projeto/$nome $CASA/catkin_ws/src/$nome
done
[ -f /etc/ros/rosdep/sources.list.d/20-default.list ] || rosdep init
sudo -iu $USUARIO rosdep update --include-eol-distros -q
apt-get update -q
sudo -iu $USUARIO bash -c 'source /opt/ros/noetic/setup.bash && cd ~/catkin_ws &&
    rosdep install --from-paths src --ignore-src -y -r --rosdistro noetic' \
    || echo "AVISO: rosdep nao resolveu tudo; a compilacao dira se faz falta"

echo "== 5/5 Compilacao"
sudo -iu $USUARIO bash -c 'source /opt/ros/noetic/setup.bash && cd ~/catkin_ws &&
    catkin_make -j4 -DCMAKE_BUILD_TYPE=Release'
# No WSL, 127.0.1.1 (endereco padrao do ROS) nao responde; usar localhost
for linha in 'source /opt/ros/noetic/setup.bash' 'source ~/catkin_ws/devel/setup.bash' \
             'export GAZEBO_MODEL_PATH=~/projeto/robotica_assistiva_jm/worlds:$GAZEBO_MODEL_PATH' \
             'export ROS_HOSTNAME=localhost' 'export GAZEBO_IP=127.0.0.1'; do
    grep -qxF "$linha" $CASA/.bashrc || echo "$linha" >> $CASA/.bashrc
done
echo "INSTALACAO CONCLUIDA"
