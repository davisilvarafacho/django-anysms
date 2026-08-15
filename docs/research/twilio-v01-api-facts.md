# Twilio: fatos de API relevantes para a v0.1

Pesquisa feita em 15 de agosto de 2026. Este documento usa somente documentação, código-fonte e metadados oficiais da Twilio/PyPI. Onde há interpretação para o desenho do `django-anysms`, ela aparece explicitamente como **Implicação de design** ou **Incerteza**.

## Resumo executivo

- SMS e WhatsApp usam o mesmo recurso REST `Message`: `POST /2010-04-01/Accounts/{AccountSid}/Messages.json`.
- Toda mensagem precisa de um destinatário (`To`), um remetente (`From` ou `MessagingServiceSid`) e conteúdo (`Body`, `MediaUrl` ou `ContentSid`).
- WhatsApp usa endereços de canal no formato `whatsapp:+E164`. Texto livre usa `Body`, mas só pode ser enviado durante a janela de atendimento de 24 horas. Fora dela, deve-se usar um Content Template aprovado.
- Templates usam `ContentSid` (`HX...`) e, quando necessário, `ContentVariables` como string JSON. `Body` e `MediaUrl` não devem acompanhar `ContentSid`.
- O status inicial vem na resposta síncrona da criação e não gera callback. Callbacks posteriores podem chegar fora de ordem.
- O callback de status é um `POST application/x-www-form-urlencoded`; os campos variam por canal/evento e podem aumentar sem aviso. A validação da assinatura precisa receber a URL pública exata e todos os parâmetros antes de qualquer projeção/normalização.
- A versão publicada mais recente do SDK Python na data da pesquisa é `twilio==9.11.0`.

Fontes principais: [Message Resource](https://www.twilio.com/docs/messaging/api/message-resource), [WhatsApp API](https://www.twilio.com/docs/whatsapp/api), [Content Templates](https://www.twilio.com/docs/content/send-templates-created-with-the-content-template-builder), [status callbacks](https://www.twilio.com/docs/messaging/guides/track-outbound-message-status), [segurança de webhooks](https://www.twilio.com/docs/usage/webhooks/webhooks-security) e [SDK Python 9.11.0](https://github.com/twilio/twilio-python/tree/9.11.0).

## 1. Envio: um recurso para SMS e WhatsApp

A Twilio cria SMS e mensagens de WhatsApp pelo mesmo [Message Resource](https://www.twilio.com/docs/messaging/api/message-resource):

```text
POST https://api.twilio.com/2010-04-01/Accounts/{AccountSid}/Messages.json
Content-Type: application/x-www-form-urlencoded
```

O contrato mínimo da criação é:

| Papel | Alternativas da Twilio | Observações |
| --- | --- | --- |
| Destinatário | `To` | SMS: telefone E.164. WhatsApp: `whatsapp:+E164`. |
| Remetente | `From` ou `MessagingServiceSid` | Com `MessagingServiceSid` e sem `From`, a Twilio escolhe um sender do pool. |
| Conteúdo | `Body`, `MediaUrl` ou `ContentSid` | A v0.1 decidiu cobrir texto de SMS/WhatsApp e Content Templates de WhatsApp, não mídia livre. |
| Rastreamento | `StatusCallback` opcional | O callback definido na mensagem substitui o callback configurado no Messaging Service. |

A biblioteca Python expõe esses nomes em `snake_case` por meio de `client.messages.create(...)`: `to`, `from_`, `messaging_service_sid`, `body`, `content_sid`, `content_variables` e `status_callback`. A assinatura gerada pode ser conferida no [código oficial da tag 9.11.0](https://github.com/twilio/twilio-python/blob/9.11.0/twilio/rest/api/v2010/account/message/__init__.py).

O objeto retornado é um `MessageInstance`. Entre os dados relevantes para um resultado normalizado estão `sid`, `status`, `from_`, `to`, `messaging_service_sid`, `num_segments`, `error_code`, `error_message`, datas e preço. A definição está no mesmo [arquivo gerado do recurso](https://github.com/twilio/twilio-python/blob/9.11.0/twilio/rest/api/v2010/account/message/__init__.py).

Falhas de REST do SDK usam `TwilioRestException`, que expõe informações como status HTTP, URI, mensagem, código Twilio, método e detalhes. Fonte: [exceptions.py da tag 9.11.0](https://github.com/twilio/twilio-python/blob/9.11.0/twilio/base/exceptions.py).

### Implicações de design

- Um backend Twilio pode compartilhar praticamente todo o caminho de envio entre `SMSMessage` e `WhatsAppMessage`; a diferença principal é como os endereços e o conteúdo são serializados.
- O resultado normalizado deve guardar pelo menos o ID do provedor (`message.sid`) e o status inicial (`message.status`). O status inicial não será recuperado por callback.
- `From` e `MessagingServiceSid` são duas estratégias de remetente, não dois campos universalmente obrigatórios.

## 2. Remetentes e identificadores

### Formas de remetente

Segundo a [referência do Message Resource](https://www.twilio.com/docs/messaging/api/message-resource), `From` pode ser:

- número Twilio em E.164;
- Alphanumeric Sender ID;
- short code;
- endereço de canal, como `whatsapp:+15554449999`;
- outros tipos específicos da plataforma que não fazem parte do escopo desta v0.1.

O sender deve estar hospedado na Twilio e pertencer à conta que cria a mensagem. Quando se usa um Messaging Service, `From` pode ser omitido ou pode selecionar explicitamente um sender que pertença ao pool do serviço.

Para WhatsApp, o número precisa estar registrado como WhatsApp Sender. A Twilio aceita número Twilio ou número externo, mas o envio de mensagens continua usando o endereço `whatsapp:+E164`, não o SID administrativo do sender. Fontes: [registro de WhatsApp Senders](https://www.twilio.com/docs/whatsapp/register-senders-using-api) e [Senders API](https://www.twilio.com/docs/whatsapp/api/senders).

### SIDs que não devem ser confundidos

| Identificador | Prefixo/padrão documentado | Papel na v0.1 |
| --- | --- | --- |
| Account SID | `AC...` | Conta usada no endpoint e na autenticação. |
| Message SID | `SM...` ou `MM...` | Identidade da mensagem; aparece como `sid` na resposta e `MessageSid` no callback. |
| Messaging Service SID | `MG...` | Alternativa a `From` e associação da mensagem ao serviço. |
| Content SID | `HX...` | Identifica um Content Template. |
| WhatsApp Sender SID | `XE...` | Recurso administrativo da Senders API; não é o valor de `From` no envio. |

Os quatro primeiros padrões estão na [referência do Message Resource](https://www.twilio.com/docs/messaging/api/message-resource); o `XE...` aparece na [Senders API](https://www.twilio.com/docs/whatsapp/api/senders).

**Incerteza:** callbacks de canais documentam `ChannelInstallSid`, enquanto a Senders API atual usa `XE...` como Sender SID. As fontes consultadas não demonstram que sejam o mesmo identificador. A v0.1 não deve igualá-los nem normalizá-los para o mesmo campo sem evidência adicional.

## 3. WhatsApp: texto livre e Content Templates

### Texto livre

Quando o usuário envia uma mensagem para a empresa, abre-se uma janela de atendimento por 24 horas a partir da última mensagem recebida. Dentro dela, a empresa pode enviar texto livre; fora dela, somente template aprovado. Fontes: [conceitos do WhatsApp na Twilio](https://www.twilio.com/docs/whatsapp/key-concepts) e [WhatsApp API](https://www.twilio.com/docs/whatsapp/api).

O envio de texto livre usa o Message Resource comum:

```python
client.messages.create(
    body="Olá!",
    from_="whatsapp:+5511999999999",
    to="whatsapp:+5511888888888",
)
```

A forma `Body` + endereços `whatsapp:+E164` é mostrada na [documentação oficial da WhatsApp API](https://www.twilio.com/docs/whatsapp/api).

### Content Templates

Para um template criado no Content Template Builder:

- `ContentSid` é obrigatório e identifica o conteúdo preconfigurado;
- `ContentVariables` é opcional e deve ser uma **string JSON** com pares nome/valor;
- um template pode declarar até 100 variáveis; `ContentVariables` fornece as substituições dessas variáveis;
- `Body` e `MediaUrl` devem ser excluídos, pois `ContentSid` substitui ambos;
- fora da janela de 24 horas, um template de WhatsApp precisa ter aprovação do WhatsApp.

Fonte: [Send templates created with the Content Template Builder](https://www.twilio.com/docs/content/send-templates-created-with-the-content-template-builder). A exigência de JSON string também aparece no [erro 92007](https://www.twilio.com/docs/api/errors/92007).

Exemplo Python coerente com o [quickstart oficial](https://www.twilio.com/docs/whatsapp/quickstart):

```python
import json

client.messages.create(
    from_="whatsapp:+5511999999999",
    to="whatsapp:+5511888888888",
    content_sid="HX0123456789abcdef0123456789abcdef",
    content_variables=json.dumps({"1": "15/08/2026"}),
)
```

Desde 1º de abril de 2025, a Twilio informa que templates de WhatsApp fora da janela não devem mais ser enviados como um `Body` que imita o texto aprovado; devem usar `ContentSid` e `ContentVariables`. Fonte: [erro 63016](https://www.twilio.com/docs/api/errors/63016) e [aviso oficial de migração](https://help.twilio.com/articles/19816296822299).

### Implicação de design

`WhatsAppMessage` deve representar duas formas mutuamente exclusivas de conteúdo:

1. texto livre: `body`;
2. template: `content_sid` e `variables` opcionais.

Aceitar `body` junto de `content_sid` cria uma combinação que a própria documentação manda excluir. O backend Twilio deve serializar o mapping de variáveis para JSON; a interface pública não precisa exigir que o usuário forneça JSON manualmente.

### Incerteza: Messaging Service e templates

A página [Send templates created with the Content Template Builder](https://www.twilio.com/docs/content/send-templates-created-with-the-content-template-builder) diz inicialmente para configurar um Messaging Service. Por outro lado:

- o [Message Resource](https://www.twilio.com/docs/messaging/api/message-resource) define o remetente como `From` **ou** `MessagingServiceSid`;
- o aviso oficial de migração diz que `MessagingServiceSid` passou a ser opcional em 22 de agosto de 2024;
- exemplos oficiais enviam `ContentSid` com `From`.

Assim, as fontes oficiais não são perfeitamente consistentes. Para a v0.1, a leitura mais compatível com a referência da API é suportar tanto `From` quanto `MessagingServiceSid`, sem tornar Messaging Service obrigatório. Isso deve ser coberto por teste de integração real antes de uma garantia forte na documentação do pacote.

## 4. Status da mensagem

### Enum completo do recurso

O [Message Resource](https://www.twilio.com/docs/messaging/api/message-resource) documenta:

| Status | Direção/semântica relevante |
| --- | --- |
| `accepted` | Inicial de envio imediato por Messaging Service. |
| `scheduled` | Inicial de mensagem agendada por Messaging Service. |
| `canceled` | Agendamento cancelado antes do envio. |
| `queued` | Mensagem pronta/enfileirada para um sender. |
| `sending` | Em despacho para a operadora/canal upstream. |
| `sent` | Aceita pelo upstream mais próximo. Não significa necessariamente entregue ao aparelho. |
| `failed` | Falhou antes de ser enviada. |
| `delivered` | A Twilio recebeu confirmação de entrega do upstream e, quando disponível, do aparelho. |
| `undelivered` | O recibo de entrega indicou que a mensagem não foi entregue. |
| `read` | RCS/WhatsApp: destinatário abriu a mensagem e tem recibos de leitura habilitados. |
| `receiving` / `received` | Estados de mensagens recebidas, fora do fluxo outbound principal da v0.1. |
| `partially_delivered` | Consta como deprecated. |

### Estados que geram callback

O guia [Outbound Message Status in Status Callbacks](https://www.twilio.com/docs/messaging/guides/outbound-message-status-in-status-callbacks) distingue status do recurso de transições notificadas:

- sem Messaging Service, o estado inicial é `queued`;
- com Messaging Service e envio imediato, o inicial é `accepted`;
- com agendamento, o inicial é `scheduled`;
- **não existe callback para o status inicial**; ele vem na resposta do `create`;
- um Messaging Service emite `queued` quando escolhe o sender/chega a hora de enviar;
- depois da fila: sucesso de envio gera `sent`, falha gera `failed`;
- sucesso de entrega gera `delivered`, falha de entrega gera `undelivered`;
- WhatsApp/RCS podem chegar a `read`;
- uma mensagem agendada cancelada pode gerar `canceled`.

**Incerteza:** `sending` existe no enum do recurso, mas o guia de callbacks não o lista entre as transições notificadas. O parser pode reconhecê-lo como status Twilio conhecido, mas a biblioteca não deve prometer que um callback `sending` será recebido.

## 5. Callback de status: transporte e campos

O callback é um `POST` com `Content-Type: application/x-www-form-urlencoded`. A Twilio avisa que campos variam por canal e evento e que novos campos podem ser acrescentados sem aviso. Fonte: [Track the Message Status of Outbound Messages](https://www.twilio.com/docs/messaging/guides/track-outbound-message-status).

### Campos centrais e documentados por exemplo

| Campo Twilio | Uso |
| --- | --- |
| `MessageSid` | Identidade da mensagem. |
| `MessageStatus` | Estado no momento em que o callback foi enviado. |
| `ErrorCode` | Presente/pertinente quando o status é `failed` ou `undelivered`. |
| `AccountSid` | Conta associada. |
| `MessagingServiceSid` | Serviço associado, quando aplicável. |
| `From` / `To` | Endereços da mensagem. |
| `ApiVersion` | Versão da API. |
| `SmsSid` / `SmsStatus` | Aliases legados presentes nos exemplos oficiais. |

A [amostra de callback entregue](https://www.twilio.com/docs/messaging/guides/outbound-message-logging) contém `MessageStatus`, `MessageSid`, `MessagingServiceSid`, `AccountSid`, `From`, `ApiVersion`, `To`, `SmsStatus` e `SmsSid`. Como a Twilio promete apenas um subconjunto variável, o parser não deve exigir todos esses campos para todo evento; os identificadores/status indispensáveis ao evento normalizado são `MessageSid` e `MessageStatus`.

### Campos por canal

Para a maioria dos SMS com `delivered` ou `undelivered`, a Twilio pode enviar:

- `RawDlrDoneDate`: data repassada do DLR da operadora no formato `YYMMDDhhmm`.

Para WhatsApp e outros canais, pode enviar:

- `ChannelInstallSid`;
- `ChannelStatusMessage`, somente quando a entrega falha;
- `ChannelPrefix`;
- `EventType`; para recibo de leitura suportado, o valor é `READ`.

Fonte: [campos de callback por canal](https://www.twilio.com/docs/messaging/guides/track-outbound-message-status).

Os callbacks podem ocorrer em sucessão rápida e **não há garantia de ordem de chegada**. A Twilio também recomenda conciliar via API quando callbacks não forem recebidos. Fontes: [tracking de status](https://www.twilio.com/docs/messaging/guides/track-outbound-message-status) e [boas práticas de logging](https://www.twilio.com/docs/messaging/guides/outbound-message-logging).

O payload de status documentado não oferece um identificador único do evento nem um timestamp universal que permita reordenar todos os callbacks. `MessageSid` identifica a mensagem, não uma ocorrência de callback. Portanto, a v0.1 não deve inventar garantias de deduplicação ou ordenação a partir desses campos.

Os valores de `error_code` e `error_message` podem mudar conforme a Twilio melhora os erros; a referência recomenda não usá-los programaticamente. Eles são úteis como diagnóstico, mas não constituem uma taxonomia portável/estável entre provedores. Fonte: [campos de erro do Message Resource](https://www.twilio.com/docs/messaging/api/message-resource).

### Implicações para `DeliveryEvent`

Um evento normalizado pode extrair, sem perder a origem:

```text
provider = "twilio"
channel = "sms" | "whatsapp" | desconhecido
message_id = MessageSid
status = MessageStatus
from_ = From | None
to = To | None
error_code = int(ErrorCode) | None
error_message = ChannelStatusMessage | None
raw = payload completo
```

O consumidor não deve deduzir monotonicamente o estado mais novo apenas pela ordem em que recebeu eventos. Como a v0.1 não persiste estado, essa responsabilidade precisa ser documentada para quem consumir o parser.

## 6. Validação de assinatura no SDK Python

A Twilio envia `X-Twilio-Signature` em seus webhooks. Para validar um callback form-urlencoded, o SDK oficial oferece:

```python
from twilio.request_validator import RequestValidator

is_valid = RequestValidator(auth_token).validate(
    public_request_url,
    all_form_parameters,
    x_twilio_signature,
)
```

Fontes: [segurança de webhooks](https://www.twilio.com/docs/usage/webhooks/webhooks-security), [tutorial Django da Twilio](https://www.twilio.com/docs/usage/tutorials/how-to-secure-your-django-project-by-validating-incoming-twilio-requests) e [implementação de `RequestValidator` 9.11.0](https://github.com/twilio/twilio-python/blob/9.11.0/twilio/request_validator.py).

Requisitos relevantes:

- usar o **Auth Token da conta** para validar, mesmo quando o cliente REST usa API Key/API Secret;
- fornecer a URL pública exata que a Twilio chamou, incluindo query string e encoding;
- fornecer todos os parâmetros do form, não uma lista fixa de campos conhecidos;
- validar antes de descartar campos desconhecidos ou normalizar o payload;
- não implementar o algoritmo manualmente; a Twilio usa HMAC-SHA1 e recomenda o validador do SDK;
- query parameters pertencem à URL passada ao validador, não ao argumento de form parameters.

O `RequestValidator` oficial reconhece `getlist`, portanto aceita o `QueryDict` do Django preservando valores repetidos. O exemplo Django da Twilio usa `request.build_absolute_uri()`, `request.POST` e `HTTP_X_TWILIO_SIGNATURE`.

O tutorial também alerta que terminação TLS/proxy reverso pode fazer o Django enxergar outra URL, causando falha de assinatura. O parser de baixo nível deve possibilitar que a aplicação forneça explicitamente a URL pública original, sem reconstruí-la silenciosamente a partir de headers não confiáveis.

Embora o validador também suporte JSON bruto quando existe `bodySHA256`, callbacks de status de Messaging estão documentados como form-urlencoded. Suporte genérico a JSON pode ficar fora da v0.1 sem impedir o caso Twilio pesquisado.

## 7. O que significa preservar `raw`

Para forward compatibility, `raw` deve reter:

- nomes/casing originais dos campos Twilio;
- todos os campos recebidos, inclusive desconhecidos;
- todos os valores de uma chave repetida;
- valores antes da conversão para enums, inteiros ou campos normalizados.

Uma chamada a `request.POST.dict()` não é suficiente para esse contrato, pois reduz um multimap a um valor por chave. O `QueryDict` completo pode ser validado diretamente; para armazená-lo no evento sem acoplar o dataset ao Django, uma representação portável seria `Mapping[str, tuple[str, ...]]`.

**Incerteza de contrato:** "dados originais" pode significar duas coisas diferentes:

1. payload completo já decodificado, com todas as chaves/valores;
2. bytes exatos do corpo HTTP, preservando ordem e percent-encoding.

Um mapping `raw` atende (1), mas não atende (2). Se houver requisito forense byte a byte, seria necessário um campo separado como `raw_body: bytes` (e possivelmente headers/URL). Para a v0.1 descrita, o requisito parece ser o payload completo decodificado, mas isso deve ser confirmado no contrato público.

Outra ressalva: `@dataclass(frozen=True)` não torna um `dict` interno imutável. Se a imutabilidade profunda fizer parte do contrato, `raw` precisa conter estruturas imutáveis ou uma cópia protegida.

## 8. SDK Python atual e dependências

Em 15 de agosto de 2026, a versão mais recente publicada é [`twilio==9.11.0`](https://pypi.org/project/twilio/9.11.0/), lançada em 11 de agosto de 2026. A [release oficial no GitHub](https://github.com/twilio/twilio-python/releases/tag/9.11.0) aponta para a mesma versão.

O [`setup.py` da tag 9.11.0](https://github.com/twilio/twilio-python/blob/9.11.0/setup.py) declara:

```text
python_requires >= 3.7.0
requests >= 2.0.0
PyJWT >= 2.0.0, < 3.0.0
aiohttp >= 3.8.4
aiohttp-retry >= 2.8.3
```

Essas quatro bibliotecas são dependências obrigatórias do pacote `twilio`, inclusive quando o `django-anysms` usar somente o cliente síncrono. Isso reforça a decisão de expor Twilio como extra opcional, por exemplo `django-anysms[twilio]`.

**Incerteza de suporte a Python:** o metadata/setup aceita Python `>=3.7` e ainda contém classifiers de 3.7 a 3.13, enquanto o [README da tag](https://github.com/twilio/twilio-python/tree/9.11.0#supported-python-versions) lista suporte ativo a Python 3.10–3.13. Para definir a matriz do `django-anysms`, o README deve ser tratado como a declaração operacional mais conservadora, mas a divergência é da própria fonte oficial.

**Incerteza de pin:** `twilio>=9,<10` é uma política plausível para o extra inicial, não um requisito publicado pela Twilio. A pesquisa confirmou que 9.11.0 contém todas as APIs necessárias, mas não estabeleceu o menor patch/major que o projeto deseja suportar. Um teto `<10` também seria uma escolha de compatibilidade do `django-anysms`, não evidência de que a Twilio 10 será incompatível.

## 9. Particularidades oficiais para SMS no Brasil

O [guia oficial de SMS para o Brasil](https://www.twilio.com/en-us/guidelines/br/sms) é mutável e deve ser consultado regularmente. Na data da pesquisa, ele informa:

- two-way SMS e concatenação são suportados, com ressalvas por sender/encoding;
- NEXTEL usa 140 caracteres por segmento e as demais operadoras, 160;
- envio a telefone fixo falha com HTTP 400/código 21614, sem registro da mensagem nos logs nem cobrança;
- algumas redes têm limitações de caracteres/Unicode ou de delivery report;
- marketing é proibido fora de 09:00–22:00 no horário local e durante todo o domingo;
- Dynamic Alphanumeric Sender ID não é suportado;
- Alphanumeric Sender ID pré-registrado é suportado/opcional, preservado, leva cerca de dez semanas, restringe-se a TIM/Claro/Vivo e a Twilio recomenda uppercase;
- long code brasileiro só pode ser usado para P2P;
- um número internacional SMS-capable pode enviar A2P ao Brasil, mas o sender não é preservado e pode ser reescrito fora da Twilio;
- short code é suportado e preservado, com provisioning estimado em duas a quatro semanas.

Essas regras não devem ser codificadas como validação estática da biblioteca: são dependentes de operadora, regulação e atualizações do provedor. Elas pertencem à documentação operacional do backend e, quando relevante, a erros normalizados retornados pela Twilio.

## 10. Decisões sugeridas para a v0.1

As sugestões abaixo são inferências apoiadas nos fatos anteriores, não contratos da Twilio:

1. `SMSMessage` e `WhatsAppMessage` compartilham interface e backend, mas validam conteúdo/endereco de forma específica.
2. Cada mensagem tem exatamente um `to`, em E.164 na API pública; o backend adiciona `whatsapp:` somente para WhatsApp.
3. O remetente da interface comum deve admitir sender explícito ou Messaging Service, sem forçar ambos.
4. WhatsApp representa `body` XOR `content_sid`/`variables`.
5. O resultado síncrono preserva `provider_message_id`, status inicial e, idealmente, a resposta bruta do SDK.
6. `parse_webhook` valida assinatura primeiro e retorna um dataset/evento sem efeitos colaterais.
7. `DeliveryEvent.raw` preserva o multimap completo; campos desconhecidos nunca tornam um callback inválido depois que a assinatura foi aceita.
8. O enum normalizado deve ter escape hatch para status desconhecido, pois a Twilio pode evoluir os eventos.
9. `ErrorCode` e `ChannelStatusMessage` permanecem diagnósticos do provedor, não categorias universais estáveis.
10. A documentação deve alertar que callbacks podem chegar fora de ordem e que o estado inicial não gera callback.
