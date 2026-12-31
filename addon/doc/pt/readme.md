# Identificador de Música NVDA

## Informações

A informação sobre a versão e a compatibilidade com o NVDA consta do manifesto do extra, acessível através da Loja de extras ou do gestor de extras.

[Transferir a última versão do extra](https://raw.githubusercontent.com/franciscoarsfigueiredo/IdentificadormusicaNVDA/main/download/identificadorMusicaNVDA.nvda-addon)

## Apresentação

Este extra permite identificar músicas que estão a tocar no computador, músicas captadas pelo microfone e ficheiros musicais. Permite também consultar os metadados da música em reprodução no Windows. Esta edição independente não inclui integrações não oficiais nem binários de terceiros. A edição anterior é um extra separado.

## Comandos de teclado

- NVDA+Ctrl+Shift+M: identificar música através da fonte de áudio configurada.
- NVDA+Ctrl+Shift+Alt+M: identificar o ficheiro selecionado no Explorador do Windows.

Os comandos podem ser alterados em Preferências, Definir comandos, na categoria Identificador de Música NVDA.

## Menu do extra

Pressione NVDA+N e entre em Ferramentas, Identificador de Música NVDA.

- Configuração: alterar as preferências e as chaves de acesso.
- Identificar ficheiro: escolher um ficheiro musical e o serviço de identificação.
- Metadados do Windows: consultar a música em reprodução.
- Repetir pesquisa: pesquisar novamente a última gravação, escolhendo o serviço.
- Abrir pasta do Chromaprint: abrir a pasta onde deve colocar o fpcalc.exe.
- Abrir diagnóstico: abrir a pasta dos ficheiros de diagnóstico.
- Ajuda: abrir este documento.

## Configuração

### Fonte de áudio

Escolha Áudio do sistema para identificar música reproduzida no computador ou Microfone para identificar música ambiente. Neste último caso, escolha o dispositivo de entrada ou mantenha o microfone predefinido do Windows.

### Duração e serviço

Escolha AudD ou ACRCloud como serviço de identificação de áudio. Ambos requerem credenciais próprias e podem implicar custos. A duração da captação pode variar entre 10 e 120 segundos; o valor inicial é 15 segundos. AudD e ACRCloud recebem os primeiros 10 segundos da gravação.

A pesquisa automática está desativada por defeito. Se a ativar, só será tentado outro serviço configurado se autorizar individualmente pesquisas automáticas pagas nesse serviço. A escolha direta de um serviço pago também pode gerar custos.

## Serviços de identificação

### AcoustID

Destina-se à identificação de ficheiros musicais completos, não de gravações curtas pelo microfone ou pela placa de som. O serviço é gratuito para utilização não comercial, segundo as [condições de utilização](https://acoustid.org/webservice). Utiliza o Chromaprint (fpcalc.exe) para gerar uma impressão digital dos primeiros 120 segundos e envia também a duração total do ficheiro.

Registe uma aplicação para obter a chave API de aplicação.

[Registar aplicação no AcoustID](https://acoustid.org/new-application)

Obtenha também a chave de utilizador e introduza-a no campo correspondente. A partir de 1 de janeiro de 2027, esta chave é obrigatória.

[Obter chave de utilizador do AcoustID](https://acoustid.org/api-key)

Introduza as chaves na configuração do extra.

#### Instalar o Chromaprint

O fpcalc.exe não acompanha o extra. Descarregue o arquivo ZIP oficial para Windows de 64 bits (windows-x86_64), por exemplo a versão 1.6.2.

[Descarregar Chromaprint](https://github.com/acoustid/chromaprint/releases)

Descompacte o ZIP. No menu do extra, escolha Abrir pasta do Chromaprint e copie para essa pasta apenas o ficheiro fpcalc.exe.

Numa instalação normal do NVDA, a pasta é:

`%APPDATA%\nvda\identificadorMusicaNVDA`

Numa versão portátil, a pasta identificadorMusicaNVDA fica dentro da configuração ativa do NVDA. A opção do menu abre sempre a pasta correta.

Não é necessário reiniciar o NVDA. O executável permanece na pasta de configuração durante as atualizações do extra. Se utilizar também o extra Identificador de Música original, copie o fpcalc.exe para a pasta própria desta edição. Sem o executável, apenas a identificação por AcoustID fica indisponível.

### AudD

Permite identificar áudio do sistema ou do microfone. Crie uma conta e obtenha o token API no painel do serviço.

[Painel do AudD](https://dashboard.audd.io/)

Introduza o token no campo Token AudD. Consulte as condições e os custos na sua conta antes de utilizar o serviço.

### ACRCloud

Permite identificar áudio do sistema ou do microfone. Entre na consola e crie um projeto de reconhecimento de música com a base de dados ACRCloud Music, adequado a áudio gravado (Recorded Audio).

[Consola do ACRCloud](https://console.acrcloud.com/)

Copie os três dados do projeto para os campos correspondentes do extra: Host para Servidor ACRCloud, Access Key para Chave ACRCloud e Access Secret para Segredo ACRCloud.

Consulte as condições e os custos na sua conta antes de utilizar o serviço.

## Identificar música durante a reprodução

Configure a fonte de áudio e o serviço pretendido. Com a música a tocar, pressione NVDA+Ctrl+Shift+M e aguarde o resultado. Evite outras fontes de som durante a captação.

## Identificar um ficheiro musical

Selecione um ficheiro no Explorador do Windows e pressione NVDA+Ctrl+Shift+Alt+M. Se o extra não conseguir obter o ficheiro selecionado, abre uma janela para o escolher.

Também pode utilizar a opção Identificar ficheiro no menu do extra.

O ficheiro é identificado pelo AcoustID. Aguarde o resultado. O ficheiro original não é alterado.

## Metadados do Windows

Com a música a tocar, escolha Metadados do Windows no menu do extra. A consulta é local e não capta áudio, não necessita de chaves API nem contacta serviços externos.

O extra tenta os seguintes métodos pela ordem indicada:

- Sessões multimédia do Windows (SMTC): identifica o título e o intérprete disponibilizados pelos leitores compatíveis, dando prioridade à sessão em reprodução.
- Winamp: se estiver a tocar, consulta o texto do título da janela. Quando o formato for Intérprete - Música, separa os dois elementos. Em formatos personalizados, pode apresentar apenas a descrição do leitor. Se o título estiver oculto ou a deslocar-se, a identificação pode falhar.
- Windows Media Player clássico: tenta ligar temporariamente ao leitor já aberto através da interface COM documentada pela Microsoft, em modo de leitura. Só apresenta resultados se o leitor confirmar que está em reprodução. A consulta é isolada no PowerShell e utiliza código C# de origem compilado localmente pelo próprio Windows; não distribui DLLs. Esta integração pode depender da instalação do leitor e das políticas do Windows.
- VLC (leitor clássico, interface Qt): consulta o título da janela do VLC já aberto e tenta confirmar a reprodução através da interface de acessibilidade do Windows, sem pressionar botões. Se o título tiver o formato Intérprete - Música, separa os dois elementos. Não requer plugins, interface Web, palavra-passe nem alterações às preferências do VLC. Depende de o leitor apresentar as informações no título e de os controlos de reprodução estarem acessíveis; outros idiomas, versões ou temas podem limitar a confirmação da reprodução.

Se estiverem vários leitores a tocar, o extra dá prioridade aos métodos pela ordem indicada. Para testar um leitor específico, deixe apenas esse leitor em reprodução. A indicação reprodução não confirmada significa que foi possível obter uma descrição da música, mas não confirmar que estava a tocar.

Se nenhum leitor disponibilizar o título por estes métodos, esta opção não consegue identificar a música pelo som. Em caso de erro, escolha Abrir diagnóstico para consultar diagnostico-metadados.json.

## Resultados

A janela de resultados apresenta o título, o intérprete e a pontuação de correspondência, quando disponibilizada pelo serviço. Utilize Copiar informação para copiar o resultado ou Fechar para sair.

## Diagnóstico e privacidade

A opção Abrir diagnóstico dá acesso à gravação audio.wav e aos ficheiros diagnostico.json, diagnostico-ficheiro.json e diagnostico-metadados.json, quando existentes. Reveja o conteúdo dos diagnósticos antes de os partilhar. O diagnóstico dos metadados indica os métodos tentados e não guarda intencionalmente os títulos ou intérpretes identificados.

As configurações são guardadas no ficheiro identificadorMusicaNVDA.json, na pasta de configuração do NVDA. Numa instalação normal, o caminho é `%APPDATA%\nvda\identificadorMusicaNVDA.json`.

As chaves API são guardadas localmente em texto simples. Não partilhe este ficheiro. O áudio é enviado aos serviços de reconhecimento acústico escolhidos; o AcoustID recebe a impressão digital e a duração do ficheiro. A gravação permanece localmente disponível para repetir a pesquisa.

## Licenças

O código-fonte original utiliza a licença GNU GPL versão 2 ou posterior. Esta edição independente é distribuída sob a licença GNU GPL versão 3. O software instalado separadamente mantém as suas próprias licenças.

[Licença GPL](../../COPYING.txt)

[Avisos de terceiros](../licenses/THIRD-PARTY-NOTICES.txt)

O pacote inclui código-fonte original Python e PowerShell, documentação e traduções gettext. Não redistribui executáveis, ambientes de execução nem bibliotecas externas de reconhecimento. Os serviços têm condições de utilização próprias.

## Alterações

Consulte o [histórico de alterações](https://github.com/franciscoarsfigueiredo/IdentificadormusicaNVDA/blob/main/CHANGELOG.md) no GitHub.
