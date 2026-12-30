# Diário de desenvolvimento

Registro do trabalho feito no projeto de teleoperação do braço Kinova Jaco 2 (`j2n6s300`) com a pulseira Myo: o que foi feito, por quê, quando, se deu certo e se ajudou.

- **Período:** 30/12/2026, das 13:52 às 17:25.
- **Quem fez:** o trabalho foi pedido e acompanhado pelo autor do projeto e executado com o Claude Code, um assistente de IA.
- **De onde vêm os horários:** do registro da conversa e do histórico do Git.
- **O que não entra aqui:** o desenvolvimento anterior a essa data, que está no histórico do Git.

## Situação atual

**O projeto roda no Windows, em simulação, sem dual boot e sem a pulseira.** O braço responde a movimentos simulados do Myo e a um registro real gravado com a pulseira. **Ainda não foi testado com a pulseira conectada nem com o braço real.**

## Resumo

| Hora | O que foi feito | Deu certo? | Ajudou? |
|---|---|---|---|
| 13:52 | Diagnóstico geral | Sim | Sim, definiu as prioridades |
| 14:19 | Correção do `Jaco_myo.py` e testes | Sim | Sim, tornou o controle utilizável |
| 14:26 | Troca do nome "engg02" | Sim, na segunda tentativa | Sim, na organização |
| 14:30 | Diagnóstico de espaço em disco | Sim | Sim, mostrou que cabia |
| 14:34 | Instalação no Windows com WSL2 | Sim, com correções depois | Sim, permitiu simular |
| 14:48 | União em um repositório só | Sim | Sim, há um só lugar para tudo |
| 14:51 | Publicação no GitHub | Sim | Sim, serve de cópia e facilita compartilhar |
| 15:03 | Arquivamento dos repositórios antigos | Em parte (1 de 2) | Em parte |
| 15:41 | Correção do Gazebo que não abria | Sim | Sim |
| 15:45 | Correção do terminal do VS Code | Sim, com um incidente | Sim |
| 15:52 | Correção do RViz sem o braço | Sim | Sim |
| 16:42 | Movimento do braço sem o Myo | Sim | Sim, confirmou a simulação |
| 17:03 | Busca por registros de posições | Sim | Sim, achou o registro do Myo |
| 17:08 | Simulação com o registro do Myo | Sim | Sim, e revelou um problema |
| 17:15 | Gráfico 3D das trajetórias | Sim | Sim, mostra a diferença entre pedido e feito |
| 17:25 | Gráfico 3D com vários graus de filtragem | Sim | Sim, orienta a escolha do filtro |

## O que foi feito, em ordem

### 13:52: diagnóstico geral

- **Por quê:** saber o estado do projeto antes de mudar qualquer coisa.
- **O que foi feito:** leitura do código autoral, checagem de sintaxe e contas com dados simulados e com o registro real do Myo.
- **Resultado:** foram achados seis erros críticos no `Jaco_myo.py`. O filtro de Kalman (`myo_rawt.py`) também não servia para estimar posição: com a pulseira parada e nivelada, o erro chegava a 6,2 em 20 s, contra 0,2 da integração direta.
- **Ajudou?** Sim. Definiu a ordem do trabalho e indicou usar a orientação do Myo em vez de estimar a posição.

### 14:19: correção do `Jaco_myo.py`

- **Por quê:** os seis erros impediam o controle correto do braço.

| Erro | Correção |
|---|---|
| Componentes da orientação lidos na ordem errada | Mantida a ordem do Myo (`w, x, y, z`) |
| Ângulo do antebraço travado no limite | Vetor do antebraço normalizado |
| Garra recebia a orientação do braço humano | Mantida a orientação inicial do robô |
| Garra exigia 50 eventos de gesto | Um gesto basta |
| Atraso crescente | Leitura separada do movimento, usando só o alvo mais recente |
| Posição inicial inválida | Uso do tópico de juntas correto; sem ele, o programa não inicia |

- **Resultado:** foram criados 16 testes automáticos, e todos passam. Os erros foram recolocados de propósito, e os testes acusaram todos.
- **Ajudou?** Sim. Mais tarde, os movimentos na simulação saíram nas direções certas.

### 14:26: troca do nome "engg02" por "robotica assistiva"

- **Por quê:** padronizar o nome do projeto.
- **Resultado:** na primeira tentativa, o Windows recusou renomear as pastas. Parecia falta de permissão, mas elas estavam em uso pelo VS Code. Com ele fechado, a troca funcionou.
- **Ajudou?** Sim, na organização.

### 14:30: diagnóstico de espaço em disco

- **Por quê:** confirmar que o ambiente cabia no computador.
- **Resultado:** a estimativa foi reservar 20 GB, com 42,6 GB livres. O Ubuntu instalado ocupou 6,7 GB.
- **Ajudou?** Sim. Mostrou que não era preciso liberar espaço.

### 14:34 a 15:27: instalação sem dual boot

- **Por quê:** o projeto precisa de Ubuntu 20.04 e ROS Noetic, e o computador usa Windows.
- **O que foi feito:** instalação do WSL2, que roda o Ubuntu dentro do Windows, com ROS, Gazebo e MoveIt. Os scripts estão em `instalacao/`.
- **Resultado:** funcionou após uma reinicialização. Dois problemas apareceram nos testes:
  - **O ROS não iniciava**, porque o endereço de rede padrão não responde nesse WSL. A solução foi usar `localhost`.
  - **O braço caía ao abrir o Gazebo**, e os movimentos seguintes falhavam. O comando inicial saía antes de os controladores estarem prontos. O `move_robot.py` agora espera por eles.
- **Ajudou?** Sim. Todos os testes em simulação dependem dessa etapa.

### 14:48 e 14:51: repositório único e publicação

- **Por quê:** o código estava dividido em dois repositórios.
- **Resultado:** os dois foram unidos com o histórico completo e publicados em <https://github.com/Leonardogg1/robotica-assistiva>. Há uma cópia de segurança dos antigos no computador.
- **Ajudou?** Sim. Há um só lugar para baixar, alterar e enviar o projeto.

### 15:03: arquivamento dos repositórios antigos

- **Por quê:** evitar que alguém continue trabalhando na versão antiga.
- **Resultado:** deu certo em parte. O `kinova-ros-engg02` foi arquivado. O `engg02_jm` pertence a outra conta, e só um administrador dela pode arquivá-lo.
- **Ajudou?** Em parte. O segundo continua aberto.

### 15:41: Gazebo não abria

- **Por quê:** o `roslaunch` falhava com erro de rede no terminal do usuário.
- **Causa:** a configuração de rede não tinha sido gravada no Ubuntu, embora tivesse sido dada como pronta. Os testes passavam porque definiam esse valor por conta própria.
- **Resultado:** corrigido e testado em um terminal igual ao do usuário.
- **Ajudou?** Sim. Ficou a lição de testar do mesmo jeito que o usuário abre o programa.

### 15:45: terminal do VS Code não funcionava

- **Causa:** os terminais tinham sido abertos antes da correção da rede e mantinham a configuração antiga.
- **Resultado:** bastou reabri-los. Também foram criadas tarefas no VS Code para abrir cada programa.
- **Incidente:** um teste do assistente derrubou o Gazebo que o usuário tinha acabado de abrir. Só pode haver um Gazebo aberto por vez.
- **Ajudou?** Sim. As tarefas dispensam digitar os comandos.

### 15:52 a 16:39: RViz não mostrava o braço

- **Causa:** com o driver de vídeo do WSL, o RViz carrega o robô e indica "Ok", mas não o desenha.
- **O que foi feito:** comparação entre placa de vídeo e processador. O braço só apareceu com o processador, que passou a ser o padrão no `moveit_rviz.launch`.
- **Resultado:** funcionou, a cerca de 29 quadros por segundo, e foi confirmado pelo usuário. As primeiras validações falharam porque a janela abria fora da tela virtual usada no teste.
- **Ajudou?** Sim. Agora dá para ver e planejar movimentos no RViz.

### 16:42: movimento do braço sem o Myo

- **Por quê:** testar o braço sem depender da pulseira.
- **O que foi feito:** envio de duas posições pelo `jaco_forward.py`.
- **Resultado:** o braço chegou às duas, com erro menor que 0,005 rad (cerca de 0,3°).
- **Ajudou?** Sim. Mostrou que os controladores da simulação respondem bem. Esse script não verifica colisões.

### 17:03: busca por registros de posições

- **Por quê:** saber se havia movimentos gravados para reutilizar.
- **Resultado:** foram encontrados um registro real do Myo com 354 leituras, posições prontas do MoveIt e sequências antigas da Kinova no histórico. Nenhum arquivo guardava o caminho feito pelo braço.
- **Ajudou?** Sim. O registro do Myo foi usado na etapa seguinte.

### 17:08: simulação com o registro do Myo

- **Por quê:** testar o controle com dados reais da pulseira, sem tê-la conectada.
- **O que foi feito:** criação do `simular_myo.py`, que passa o registro pelo `Jaco_myo.py`. Ele não roda em tempo real, porque espera cada movimento terminar.
- **Resultado:** a primeira execução foi interrompida pelo limite de tempo do teste, com 1 movimento feito. As duas seguintes concluíram os 13.
- **Ajudou?** Sim, e revelou um problema: na primeira execução completa, o braço terminou com as juntas em uma configuração muito diferente da inicial. No braço real, isso pode causar um movimento grande e inesperado.

### 17:15: gráfico 3D das trajetórias

- **Por quê:** visualizar o movimento registrado e a resposta do robô.
- **O que foi feito:** o caminho da garra foi medido durante uma nova simulação, e o `plotar_trajetoria.py` gera o gráfico.

![Direção do antebraço medida pelo Myo e caminho da garra no Gazebo](kinova-ros-robotica-assistiva/resultados/trajetoria_3d.png)

- **Resultado:** o último alvo pedia 12,9 cm em X e 12,4 cm em Z. A garra terminou em 11,6 cm e 9,3 cm.
- **Ajudou?** Sim. O gráfico mostra que o braço acompanha o movimento geral, mas oscila nos alvos pequenos. A tolerância atual, de 5 cm, é maior que vários desses deslocamentos.
- **Limite:** o Myo mede orientação, não posição. O lado esquerdo do gráfico mostra para onde o antebraço apontava, não o caminho da mão.

### 17:25: gráfico 3D com vários graus de filtragem

- **Por quê:** ver quanto dá para suavizar o sinal do Myo sem perder o movimento.
- **O que foi feito:** o `plotar_filtragem.py` aplica uma média móvel à direção do antebraço, com janelas de 5 a 81 leituras.

![Direção do antebraço com graus crescentes de filtragem](kinova-ros-robotica-assistiva/resultados/filtragem_3d.png)

- **Resultado:** a média de 5 leituras reduz o percurso de 75° para 58°, com desvio máximo de 1,3°. A de 81 reduz para 33°, mas se afasta até 4,5° do sinal original.
- **Ajudou?** Sim. Mostra que filtros leves já tiram boa parte do tremor. O filtro ainda não foi aplicado ao controle do braço.

## Pendências

Antes de usar o braço real:

1. Impedir mudanças grandes de configuração das juntas em movimentos pequenos.
2. Incluir a mesa e a garrafa no MoveIt, que hoje pode planejar trajetórias através delas.
3. Criar um gesto que ligue e desligue o controle.
4. Parar o braço se o sinal do Myo for perdido.
5. Testar com a pulseira conectada, primeiro na simulação.

Para melhorar o projeto:

- Reduzir a tolerância de posição de 5 cm e medir o efeito.
- Gravar novos registros com tempo, giroscópio, sinais musculares e gestos.
- Definir quem vai usar o sistema, para qual tarefa e como medir o sucesso.
- Corrigir ou remover os scripts que não funcionam: `Mv.py`, `moveit_teste1.py` e `JACO_IK.py`.
- Arquivar o repositório `engg02_jm`.
