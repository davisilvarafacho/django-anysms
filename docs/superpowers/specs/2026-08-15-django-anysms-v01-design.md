# django-anysms v0.1 — design

Data: 15 de agosto de 2026

## Objetivo

`django-anysms` será uma biblioteca Django para envio de mensagens por provedores intercambiáveis, inspirada na filosofia do Anymail sem copiar a API de e-mail. A v0.1 entregará SMS e WhatsApp pela Twilio, incluindo texto livre, Content Templates e parsing validado de callbacks de status.

O pacote será orientado ao mercado brasileiro, mas sua abstração aceitará qualquer provedor relevante nesse mercado, independentemente do país de origem. Regras operacionais brasileiras que mudam com operadoras ou regulamentação serão documentadas, não codificadas como validações estáticas.

## Escopo da v0.1

A versão inicial permitirá:

- enviar um SMS de texto para um destinatário;
- enviar uma mensagem de WhatsApp com texto livre para um destinatário;
- enviar um Content Template de WhatsApp com variáveis;
- selecionar um provedor por alias das settings ou passar uma instância diretamente;
- obter um resultado síncrono normalizado;
- validar a assinatura e normalizar callbacks de status da Twilio;
- acessar os dados originais decodificados tanto no resultado quanto no evento.

Não haverá models, persistência, views, URLs, signals ou integração com filas.

## Princípios de design

1. SMS e WhatsApp possuem a mesma interface pública, mas tipos e validações próprios.
2. O core normaliza apenas conceitos realmente portáveis.
3. Cada provedor mantém classes e funções específicas em seu próprio pacote.
4. Recursos exclusivos de um provedor permanecem acessíveis por um escape hatch explícito.
5. Envio, parsing e validação não produzem efeitos colaterais ocultos.
6. A biblioteca nunca presume que a ordem de chegada de callbacks representa a ordem dos estados.

## Arquitetura

```text
django_anysms/
├── __init__.py
├── messages.py          # BaseMessage, SMSMessage e WhatsAppMessage
├── base.py              # contrato abstrato dos provedores
├── registry.py          # aliases, provedor padrão e instanciação
├── conf.py              # leitura lazy das settings Django
├── results.py           # SendResult
├── events.py            # DeliveryEvent, Channel e MessageStatus
├── exceptions.py        # exceções públicas normalizadas
└── providers/
    ├── __init__.py
    └── twilio/
        ├── __init__.py
        ├── provider.py  # TwilioProvider e tradução de erros
        ├── sms.py       # montagem e envio de SMS
        ├── whatsapp.py  # texto livre e Content Templates
        └── webhooks.py  # validação e parsing de callbacks
```

O core ficará diretamente em `django_anysms/`. `TwilioProvider` será a fachada que cumpre o contrato de provedor e delega operações de SMS, WhatsApp e webhooks a módulos separados. Um novo provedor adicionará outro pacote em `django_anysms/providers/` sem exigir mudanças nas classes de mensagem.

O pacote não precisará estar em `INSTALLED_APPS`, pois não terá models, AppConfig, signals ou autodiscovery. A dependência de Django será usada pela configuração lazy e pela interoperabilidade com tipos como `QueryDict`, sem obrigar o parser a controlar uma view.

## Contrato dos provedores

O contrato do core manterá operações distintas por canal:

```python
class BaseProvider:
    name: str

    def send_sms(self, message: SMSMessage) -> SendResult: ...
    def send_whatsapp(self, message: WhatsAppMessage) -> SendResult: ...
    def parse_webhook(
        self,
        *,
        public_url: str,
        form: object,
        signature: str | None,
    ) -> DeliveryEvent: ...
```

`form` deverá preservar valores repetidos, seja como `QueryDict` ou como objeto equivalente que ofereça `getlist`. Um `dict` previamente reduzido não satisfará o contrato de preservação de `raw`.

O contrato não usará um envelope genérico com condicionais de canal. Isso permite que cada implementação valide capacidades distintas sem reduzir SMS e WhatsApp ao menor denominador comum.

## Configuração e resolução de provedores

A configuração Django usará aliases:

```python
ANYSMS = {
    "DEFAULT": "twilio",
    "PROVIDERS": {
        "twilio": {
            "CLASS": "django_anysms.providers.twilio.TwilioProvider",
            "OPTIONS": {
                "account_sid": "...",
                "auth_token": "...",
                "from_": "+5511999999999",
            },
        },
    },
}
```

A resolução seguirá esta prioridade:

1. instância fornecida em `provider=`;
2. alias fornecido em `using=`;
3. alias declarado em `ANYSMS["DEFAULT"]`.

`provider` e `using` serão mutuamente exclusivos. As classes de provedor também poderão ser instanciadas diretamente, o que permite credenciais dinâmicas, testes e aplicações multi-tenant sem modificar settings globais.

O registry importará e instanciará provedores de forma lazy. Configuração ausente, alias inexistente ou classe inválida produzirá `ConfigurationError`.

## API pública das mensagens

`SMSMessage` e `WhatsAppMessage` compartilharão a mesma interface de envio:

```python
message.send(
    *,
    using: str | None = None,
    provider: BaseProvider | None = None,
    fail_silently: bool = False,
) -> SendResult
```

Os campos comuns serão:

- `to`: um único destinatário, obrigatório em E.164;
- `from_`: remetente opcional quando houver um padrão no provedor;
- `status_callback`: URL absoluta opcional;
- `provider_options`: mapping indexado pelo nome canônico do provedor.

Exemplo de escape hatch:

```python
SMSMessage(
    to="+5511888888888",
    body="Seu código é 123456",
    provider_options={
        "twilio": {"messaging_service_sid": "MG..."},
    },
)
```

Somente as opções do provedor selecionado serão interpretadas. As demais poderão permanecer na mensagem para que a aplicação altere o provider sem reconstruí-la. A implementação ativa deve rejeitar opções que não reconhece, evitando erros silenciosos de digitação.

### SMSMessage

`SMSMessage` exigirá `body` não vazio. MMS, mídia, lotes e estimativa de segmentos não fazem parte desta versão.

### WhatsAppMessage

`WhatsAppMessage` aceitará exatamente uma das modalidades:

1. texto livre por `body`;
2. template por `content_sid` e `variables` opcional.

`body` e `content_sid` serão mutuamente exclusivos. `variables` será um mapping Python; a implementação Twilio o serializará para JSON. O telefone público permanecerá em E.164 puro, e a implementação adicionará `whatsapp:` somente ao serializar a requisição.

## Validação de números e remetentes

A v0.1 exigirá E.164, como `+5511999999999`, para remetentes e destinatários telefônicos. Ela verificará apenas a forma do valor e não tentará corrigir DDD, código do país ou números nacionais.

O remetente poderá vir da mensagem ou da configuração do provider. Recursos específicos, como `MessagingServiceSid`, serão informados pelas opções Twilio. A implementação exigirá uma estratégia de remetente válida antes da chamada externa e não confundirá Message SID, Messaging Service SID, Content SID ou WhatsApp Sender SID.

## Fluxo de envio

1. A mensagem valida campos comuns e regras do canal.
2. O registry resolve a instância configurada, salvo quando uma instância explícita foi fornecida.
3. O provider valida suas opções e traduz a mensagem para a API externa.
4. A chamada síncrona é realizada uma única vez.
5. A resposta ou falha vira um `SendResult` normalizado.

A biblioteca não fará retry automático. Uma falha ambígua de transporte pode ter ocorrido depois que o provedor aceitou a mensagem; repetir silenciosamente criaria risco de duplicação.

## SendResult

`SendResult` será uma dataclass com o seguinte contrato conceitual:

```python
@dataclass(frozen=True)
class SendResult:
    provider: str
    channel: Channel
    accepted: bool
    message_id: str | None
    status: MessageStatus
    provider_status: str | None
    from_: str | None
    to: str
    error: AnySMSError | None
    raw: Mapping[str, object]
```

`accepted=True` significará apenas que o provedor aceitou a requisição. Não significará entrega no aparelho. O status inicial retornado pela Twilio será guardado nesse resultado, pois o status inicial não gera callback.

Com `fail_silently=False`, erros locais ou externos lançarão uma exceção normalizada. Com `fail_silently=True`, subclasses de `AnySMSError` produzirão `SendResult(accepted=False, error=...)` em vez de serem lançadas. Exceções comuns de programação que não pertencem à hierarquia pública não serão silenciadas.

## Status normalizados

`MessageStatus` conterá:

```text
accepted
scheduled
queued
sending
sent
delivered
read
failed
undelivered
canceled
unknown
```

`provider_status` sempre preservará o texto recebido do provedor. Valores novos ou não mapeados se tornarão `MessageStatus.UNKNOWN`, sem tornar um resultado ou callback inválido.

Não haverá uma relação de ordenação embutida entre os estados. Em especial, `sent` não significa entregue, e callbacks podem chegar fora de ordem.

Reconhecer `scheduled` e `canceled` não significa oferecer agendamento na API pública; esses valores apenas permitem representar respostas ou eventos externos sem perda.

## Parsing de callbacks

A aplicação criará sua própria view e chamará o provider:

```python
event = provider.parse_webhook(
    public_url=request.build_absolute_uri(),
    form=request.POST,
    signature=request.headers.get("X-Twilio-Signature"),
)
```

`public_url` será explícita para permitir correção em ambientes com proxy reverso ou terminação TLS. A aplicação é responsável por fornecer a URL pública exata que o provedor assinou.

A implementação Twilio executará, nesta ordem:

1. validar a assinatura com a URL pública, todos os valores do formulário e o Auth Token;
2. copiar o multimap completo para uma representação portável;
3. extrair e normalizar campos conhecidos;
4. devolver um `DeliveryEvent` sem persistência, signal ou outro efeito colateral.

Campos desconhecidos serão preservados e não causarão falha. Ausência de `MessageSid` ou `MessageStatus` produzirá `InvalidWebhookPayload`. Assinatura ausente ou inválida produzirá `InvalidWebhookSignature`.

## DeliveryEvent

`DeliveryEvent` será uma dataclass imutável:

```python
@dataclass(frozen=True)
class DeliveryEvent:
    provider: str
    channel: Channel
    message_id: str
    status: MessageStatus
    provider_status: str
    from_: str | None
    to: str | None
    error_code: str | None
    error_message: str | None
    raw: Mapping[str, tuple[str, ...]]
```

`raw` significará o payload completo já decodificado, e não os bytes HTTP exatos. Ele preservará:

- nomes e casing recebidos;
- campos desconhecidos;
- todos os valores de chaves repetidas;
- valores anteriores à conversão para enum ou outros tipos.

A implementação fará uma cópia protegida do mapping e de seus valores, usando uma visão somente leitura e tuplas, para que a imutabilidade não seja apenas superficial.

O evento não prometerá timestamp universal, identificador único de ocorrência, deduplicação ou ordenação. A aplicação consumidora será responsável por persistência e reconciliação.

## Erros públicos

A hierarquia será deliberadamente curta:

```text
AnySMSError
├── ConfigurationError
├── MessageValidationError
├── ProviderNotInstalledError
├── ProviderError
└── WebhookError
    ├── InvalidWebhookSignature
    └── InvalidWebhookPayload
```

`ProviderError` preservará, quando disponíveis, provider, status HTTP, código externo, mensagem e detalhes originais. A biblioteca não classificará códigos Twilio como permanentes ou temporários, pois essa semântica pode mudar.

`ProviderNotInstalledError` explicará qual extra instalar quando um alias apontar para uma integração cuja dependência opcional não esteja presente.

## Implementação Twilio

A Twilio será instalada como extra opcional:

```text
pip install django-anysms[twilio]
```

A faixa inicial será `twilio>=9.11,<10`. Ela poderá ser ampliada após testes demonstrarem compatibilidade com versões anteriores ou com um novo major.

SMS e WhatsApp usam o mesmo recurso Message da Twilio, mas terão serializadores separados. O módulo WhatsApp suportará:

- texto livre por `Body`;
- template por `ContentSid` e `ContentVariables` serializado como JSON;
- remetente por `From` ou `MessagingServiceSid`.

O parser usará `twilio.request_validator.RequestValidator`, nunca uma reimplementação local do algoritmo de assinatura. Novos campos de callback serão preservados em `raw`.

Detalhes e fontes oficiais estão em [`docs/research/twilio-v01-api-facts.md`](../../research/twilio-v01-api-facts.md).

## Compatibilidade

A matriz inicial será:

- Python 3.10, 3.11, 3.12 e 3.13;
- Django 5.2 LTS;
- Django 6.0 nas versões de Python que ele suporta;
- Twilio SDK 9.11.x até o último 9.x compatível.

Django 4.2 não será suportado, pois encerrou o suporte estendido em abril de 2026. Python 3.14 poderá ser adicionado quando o suporte operacional do SDK Twilio estiver claro e a matriz passar integralmente.

## Estratégia de testes

A suíte automatizada usará `pytest` e `pytest-django` e não fará chamadas externas. Ela incluirá:

- validações de `SMSMessage` e `WhatsAppMessage`;
- prioridade entre instância explícita, alias e default;
- cache e leitura lazy das settings;
- testes de contrato reutilizáveis para providers;
- serialização Twilio de SMS, WhatsApp livre e templates;
- transformação de respostas e `TwilioRestException`;
- `fail_silently` com e sem ID de mensagem;
- assinatura válida, ausente e inválida usando o validador real do SDK;
- formulários com campos desconhecidos, repetidos e ausentes;
- status conhecidos, desconhecidos e callbacks em ordem não monotônica;
- instalação e imports com e sem o extra Twilio.

A CI testará combinações representativas da matriz Python/Django, além de lint, formatação, tipos e build do pacote. Uma conta Twilio de teste poderá ser usada apenas em verificações manuais, fora da suíte padrão.

## Segurança e privacidade

- credenciais nunca serão incluídas em mensagens de erro ou `repr` de providers;
- a assinatura será verificada antes de qualquer projeção do payload;
- o parser não confiará em headers de proxy para reconstruir silenciosamente a URL pública;
- `raw` pode conter telefones e outros dados pessoais, e a documentação alertará o consumidor antes de logá-lo ou persistí-lo;
- exemplos usarão credenciais fictícias e não incentivarão secrets diretamente no código-fonte.

## Fora de escopo

- mensagens recebidas e respostas;
- MMS e mídia de WhatsApp;
- múltiplos destinatários e lotes;
- agendamento;
- persistência ou models;
- views, URLs e signals;
- API assíncrona, Celery ou outras filas;
- retries e fallback automático entre providers;
- normalização ou enriquecimento de números;
- criação, aprovação ou gerenciamento de templates;
- provisionamento de números, senders ou Messaging Services;
- preço, estimativa de segmentos e billing;
- regras brasileiras mutáveis codificadas na biblioteca.

## Critérios de aceitação

A v0.1 estará pronta quando:

1. for possível instalar o core sem o SDK Twilio;
2. `django-anysms[twilio]` instalar uma integração funcional;
3. SMS, WhatsApp livre e Content Template puderem ser enviados com um destinatário E.164;
4. aliases, provider default e instância explícita obedecerem à prioridade documentada;
5. todo envio retornar `SendResult` ou lançar uma exceção pública normalizada;
6. callbacks Twilio válidos produzirem `DeliveryEvent` com `raw` completo;
7. callbacks inválidos falharem antes da normalização;
8. um provider de teste puder cumprir a suíte de contrato sem alterar o core;
9. a matriz suportada passar em CI e o pacote puder ser construído e instalado.

## Referências

- [Pesquisa oficial da Twilio](../../research/twilio-v01-api-facts.md)
- [Versões suportadas do Django](https://www.djangoproject.com/download/)
- [Compatibilidade Python por versão do Django](https://docs.djangoproject.com/en/dev/faq/install/#what-python-version-can-i-use-with-django)
