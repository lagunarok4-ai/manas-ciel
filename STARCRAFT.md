# StarCraft II na Manas Ciel (Windows)

A aba **Jogos** inicia uma partida local de **CollectMineralShards**. O agente demonstrativo fornecido pelo PySC2 lê as unidades e envia ordens de movimento pela API do jogo. A partida dispensa captura de tela e chave de IA. O processo do agente só inicia ao clicar no botão.

## Preparar uma vez

1. Instale o StarCraft II pelo Battle.net e abra o jogo uma vez. Se a instalação estiver em um local personalizado, defina a variável de ambiente `SC2PATH` com a pasta do jogo antes de abrir a Ciel.
2. Baixe o pacote de minijogos indicado no [guia do PySC2](https://github.com/google-deepmind/pysc2#get-the-maps). Extraia o mapa para que o arquivo fique em `Maps\mini_games\CollectMineralShards.SC2Map` dentro da pasta do jogo.
3. Na pasta de `ciel.py`, com Python 3.10 de 64 bits instalado, execute no PowerShell:

```powershell
py -3.10 -m venv .venv-sc2
.\.venv-sc2\Scripts\python.exe -m pip install "pysc2==3.0.0" "protobuf==3.20.3" "numpy<1.24"
.\.venv-sc2\Scripts\python.exe -m pysc2.bin.agent --helpshort
```

4. Abra a Ciel normalmente. Em **Jogos**, clique em **Jogar uma rodada**. Quando a rodada terminar, a aba mostrará o resultado do processo. Se ocorrer um erro, confira o caminho do mapa e o registro em `%LOCALAPPDATA%\ManasCiel\pysc2.log`. A próxima rodada substitui esse registro.

O jogo roda em um processo separado e pode concluir a rodada se você sair da Ciel. O agente usa regras de coleta do PySC2 e não envia a partida ao chat.
