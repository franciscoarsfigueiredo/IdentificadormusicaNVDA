# Identificador de Música NVDA

## Informações

A informação sobre a versão e a compatibilidade com o NVDA consta do manifesto do extra, acessível através da Loja de extras ou do gestor de extras.

[Versões no GitHub](https://github.com/franciscoarsfigueiredo/IdentificadormusicaNVDA/releases)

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

Com a música a tocar, escolha Metadados do Windows no menu do extra. Esta opção consulta as sessões multimédia disponibilizadas ao Windows, dando prioridade à sessão atual se estiver em reprodução. Não capta áudio, não precisa de chaves API e não contacta serviços externos. Apenas funciona com leitores que partilham metadados com o Windows. Se nenhum leitor comunicar o título, não é possível determinar a música pelo som através desta opção. A indicação reprodução não confirmada significa que a sessão atual forneceu um título, mas não confirmou que estava a tocar. Em caso de erro, utiliza Abrir diagnóstico para consultar diagnostico-metadados.json.

## Resultados

A janela de resultados apresenta o título, o intérprete e a pontuação de correspondência, quando disponibilizada pelo serviço. Utilize Copiar informação para copiar o resultado ou Fechar para sair.

## Diagnóstico e privacidade

A opção Abrir diagnóstico dá acesso à gravação audio.wav e aos ficheiros diagnostico.json, diagnostico-ficheiro.json e diagnostico-metadados.json, quando existentes. Revê o conteúdo dos diagnósticos antes de os partilhar.

As configurações são guardadas no ficheiro identificadorMusicaNVDA.json, na pasta de configuração do NVDA. Numa instalação normal, o caminho é `%APPDATA%\nvda\identificadorMusicaNVDA.json`.

As chaves API são guardadas localmente em texto simples. Não partilhe este ficheiro. O áudio é enviado aos serviços de reconhecimento acústico escolhidos; o AcoustID recebe a impressão digital e a duração do ficheiro. A gravação permanece localmente disponível para repetir a pesquisa.

## Licenças

O código-fonte original utiliza a licença GNU GPL versão 2 ou posterior. Esta edição independente é distribuída sob a licença GNU GPL versão 3. O software instalado separadamente mantém as suas próprias licenças.

[Licença GPL](../../COPYING.txt)

[Avisos de terceiros](../licenses/THIRD-PARTY-NOTICES.txt)

O pacote inclui código-fonte original Python e PowerShell, documentação e traduções gettext. Não redistribui executáveis, ambientes de execução nem bibliotecas externas de reconhecimento. Os serviços têm condições de utilização próprias.

## Alterações

Consulte o [histórico de alterações](https://github.com/franciscoarsfigueiredo/IdentificadormusicaNVDA/blob/main/CHANGELOG.md) no GitHub.
