# Manas Ciel para Windows

Protótipo para Windows 10 e 11. Extraia o ZIP, instale o Python 3.12 ou superior com Python Launcher e Tcl/Tk, e abra `Abrir_Ciel.cmd`. Nenhum pacote adicional é necessário.

- Clique na Ciel para abrir a janela. Arraste para reposicioná-la. Use o botão direito para abrir ou sair.
- A aba Tarefas guarda uma lista local e tem um temporizador que funciona enquanto o app está aberto. Dê dois cliques numa tarefa para concluir ou reabrir.
- Use Configurar chave da API para conversar com a Ciel. A chave digitada só fica na sessão. O app também aceita a variável `OPENAI_API_KEY`. O modelo padrão é `gpt-4.1-mini`, configurável por `CIEL_OPENAI_MODEL`.
- A API da OpenAI tem faturamento separado. Confira a configuração da sua conta em https://platform.openai.com/ antes de usar o chat.
- O app envia à OpenAI apenas o texto de chat, com contexto recente e as instruções da Ciel. A lista de tarefas fica no banco `%LOCALAPPDATA%\ManasCiel\tarefas.db`. O histórico de conversa fica em memória até fechar o app.
- Esta versão não usa captura de tela, voz ou modelos locais. O chat pode revisar textos e organizar planos. As ações do app são os controles da aba Tarefas. Integração com jogos e automação de outros aplicativos estão fora desta versão.
