"""Registry of AI crawlers and fetchers, grouped by purpose.

Every entry records the vendor page it comes from (`source`). Re-verified against those pages on 2026-12-18; only agents
listed on an official vendor page are included. Notes from that check:

- Anthropic publishes the robots.txt tokens (ClaudeBot, Claude-SearchBot, Claude-User) but no full User-Agent strings;
  the strings below are the ones these bots send in practice. Firewalls match on the token, which is what the live test
  needs. Claude-Agent (Anthropic-hosted browsers acting for a user) has its own page with an example UA.
- Google's user-triggered fetchers (Google-Agent, Google-GeminiNotebook) "generally ignore robots.txt rules", and
  Google-Extended is a robots.txt control token without its own User-Agent.
- Meta's page currently prints a relative docs URL inside the UA comment; firewalls match on the
  `meta-externalagent/1.1` prefix, which is unchanged.
- ByteDance has no current English crawler page; only the `Bytespider` token is attested by the Toutiao webmaster site.
- Not added on purpose: OAI-AdsBot (only visits pages submitted as ChatGPT ads), Meta-ExternalAds and
  FacebookExternalHit (ads / link previews), Google-CloudVertexBot (crawls only on the site owner's own request),
  GoogleOther (generic R&D crawler). None of them decides whether an AI assistant can find or cite a site.
"""

from __future__ import annotations

from dataclasses import dataclass

TRAINING = 'training'
SEARCH = 'search'
USER = 'user'

PURPOSE_LABELS = {
    TRAINING: 'Model training',
    SEARCH: 'AI search / retrieval',
    USER: 'User-triggered fetch',
}

# Official vendor documentation (checked 2026-12-18).
SRC_OPENAI = 'https://developers.openai.com/api/docs/bots'
SRC_ANTHROPIC = 'https://support.claude.com/en/articles/8896518'
SRC_ANTHROPIC_AGENT = (
    'https://support.claude.com/en/articles/18234133-how-do-anthropic-hosted-browsers-identify-themselves-when-they-browse-the-web-on-a-user-s-behalf'
)
SRC_PERPLEXITY = 'https://docs.perplexity.ai/docs/resources/perplexity-crawlers'
SRC_GOOGLE_COMMON = 'https://developers.google.com/crawling/docs/crawlers-fetchers/google-common-crawlers'
SRC_GOOGLE_EXTENDED = 'https://developers.google.com/crawling/docs/google-extended'
SRC_GOOGLE_USER = 'https://developers.google.com/crawling/docs/crawlers-fetchers/google-user-triggered-fetchers'
SRC_APPLE = 'https://support.apple.com/en-us/119829'
SRC_META = 'https://developers.facebook.com/documentation/sharing/webmasters/web-crawlers'
SRC_COMMON_CRAWL = 'https://commoncrawl.org/ccbot'
SRC_AMAZON = 'https://developer.amazon.com/docs/amazonbot/amazonbot'
SRC_DUCKDUCKGO = 'https://duckduckgo.com/duckduckgo-help-pages/results/duckassistbot'
SRC_MISTRAL = 'https://docs.mistral.ai/robots'
SRC_BING = 'https://www.bing.com/webmasters/help/which-crawlers-does-bing-use-8c184ec0'
SRC_BYTEDANCE = 'https://zhanzhang.toutiao.com/'


@dataclass(frozen=True)
class Bot:
    token: str  # robots.txt product token (or the UA token for agents that don't read robots.txt)
    vendor: str
    purpose: str
    product: str  # what the bot powers, in plain words
    user_agent: str | None = None  # full UA for the live access test (None = robots.txt-only token)
    live_test: bool = False  # included in the live access test
    key: bool = False  # weighs more in the score (major AI assistants)
    source: str = ''  # official vendor documentation for the token / UA
    robots_token: bool = True  # False = the agent doesn't use robots.txt (browser agents, user fetchers that ignore it)
    browser: bool = False  # a real browser drives it: the live test uses a browser TLS fingerprint too
    robots_fallback: tuple[str, ...] = ()  # tokens whose robots.txt rules it follows when it isn't named itself


BOTS: tuple[Bot, ...] = (
    # --- training ------------------------------------------------------------------------------
    Bot('GPTBot', 'OpenAI', TRAINING, 'Training data for OpenAI GPT models',
        'Mozilla/5.0 AppleWebKit/537.36 (KHTML, like Gecko); compatible; GPTBot/1.4; +https://openai.com/gptbot', True, True,
        source=SRC_OPENAI),
    Bot('ClaudeBot', 'Anthropic', TRAINING, 'Training data for Anthropic Claude models',
        'Mozilla/5.0 AppleWebKit/537.36 (KHTML, like Gecko; compatible; ClaudeBot/1.0; +claudebot@anthropic.com)', True, True,
        source=SRC_ANTHROPIC),
    Bot('Google-Extended', 'Google', TRAINING, 'Use of content for Gemini training and grounding (robots.txt token only)', key=True,
        source=SRC_GOOGLE_EXTENDED),
    Bot('Applebot-Extended', 'Apple', TRAINING, 'Use of content for Apple Intelligence training (robots.txt token only)',
        source=SRC_APPLE),
    Bot('CCBot', 'Common Crawl', TRAINING, 'Open web archive widely used to train LLMs',
        'CCBot/2.0 (https://commoncrawl.org/faq/)', True, source=SRC_COMMON_CRAWL),
    Bot('meta-externalagent', 'Meta', TRAINING, 'Training data for Meta AI (Llama) and indexing',
        'meta-externalagent/1.1 (+https://developers.facebook.com/docs/sharing/webmasters/web-crawlers)', True, source=SRC_META),
    Bot('Bytespider', 'ByteDance', TRAINING, 'Training data for ByteDance models (Doubao)',
        'Mozilla/5.0 (Linux; Android 5.0) AppleWebKit/537.36 (KHTML, like Gecko) Mobile Safari/537.36 '
        '(compatible; Bytespider; spider-feedback@bytedance.com)', source=SRC_BYTEDANCE),
    Bot('Amazonbot', 'Amazon', TRAINING, 'Amazon products; may be used to train Amazon AI models', source=SRC_AMAZON),
    Bot('MistralAI-Training', 'Mistral', TRAINING, 'Training data for Mistral models', source=SRC_MISTRAL),
    # --- AI search / retrieval ------------------------------------------------------------------
    Bot('OAI-SearchBot', 'OpenAI', SEARCH, 'ChatGPT search results and citations',
        'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36; '
        'compatible; OAI-SearchBot/1.4; +https://openai.com/searchbot', True, True, source=SRC_OPENAI),
    Bot('Claude-SearchBot', 'Anthropic', SEARCH, 'Claude web search results',
        'Mozilla/5.0 AppleWebKit/537.36 (KHTML, like Gecko; compatible; Claude-SearchBot/1.0; +https://www.anthropic.com)', True, True,
        source=SRC_ANTHROPIC),
    Bot('PerplexityBot', 'Perplexity', SEARCH, 'Perplexity search index and citations',
        'Mozilla/5.0 (compatible; PerplexityBot/1.0; +https://perplexity.ai/perplexitybot)', True, True, source=SRC_PERPLEXITY),
    Bot('Googlebot', 'Google', SEARCH, 'Google Search, AI Overviews and AI Mode', key=True, source=SRC_GOOGLE_COMMON),
    Bot('Bingbot', 'Microsoft', SEARCH, 'Bing, Microsoft Copilot and other assistants built on the Bing index', key=True, source=SRC_BING),
    # Apple: "If robots instructions don't mention Applebot but do mention Googlebot, Applebot will follow Googlebot instructions."
    Bot('Applebot', 'Apple', SEARCH, 'Siri, Spotlight and Safari suggestions', source=SRC_APPLE, robots_fallback=('Googlebot',)),
    Bot('DuckAssistBot', 'DuckDuckGo', SEARCH, 'DuckDuckGo AI-assisted answers', source=SRC_DUCKDUCKGO),
    Bot('Amzn-SearchBot', 'Amazon', SEARCH, 'Alexa and Amazon search answers', source=SRC_AMAZON),
    Bot('Meta-WebIndexer', 'Meta', SEARCH, 'Meta AI search results and citations', source=SRC_META),
    Bot('MistralAI-Index', 'Mistral', SEARCH, 'Mistral Le Chat search index', source=SRC_MISTRAL),
    # --- user-triggered fetchers ----------------------------------------------------------------
    Bot('ChatGPT-User', 'OpenAI', USER, 'Pages ChatGPT opens when a user asks about them',
        'Mozilla/5.0 AppleWebKit/537.36 (KHTML, like Gecko); compatible; ChatGPT-User/1.0; +https://openai.com/bot', True, True,
        source=SRC_OPENAI),
    Bot('Claude-User', 'Anthropic', USER, 'Pages Claude opens when a user asks about them',
        'Mozilla/5.0 AppleWebKit/537.36 (KHTML, like Gecko; compatible; Claude-User/1.0; +Claude-User@anthropic.com)', True, True,
        source=SRC_ANTHROPIC),
    Bot('Perplexity-User', 'Perplexity', USER, 'Pages Perplexity opens when a user asks about them',
        'Mozilla/5.0 (compatible; Perplexity-User/1.0; +https://perplexity.ai/perplexity-user)', True, True, source=SRC_PERPLEXITY),
    Bot('MistralAI-User', 'Mistral', USER, 'Pages Mistral Le Chat opens for a user', source=SRC_MISTRAL),
    Bot('meta-externalfetcher', 'Meta', USER, 'Pages Meta AI opens for a user', source=SRC_META),
    Bot('Amzn-User', 'Amazon', USER, 'Pages Alexa opens for a user', source=SRC_AMAZON),
    # Agents that don't use robots.txt: only the live firewall / CDN test applies to them.
    Bot('Claude-Agent', 'Anthropic', USER, 'Browser Claude drives to complete tasks for a user (agentic browsing)',
        'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko; compatible; Claude-Agent/1.0) '
        'Chrome/154.0.0.0 Safari/537.36', True, source=SRC_ANTHROPIC_AGENT, robots_token=False, browser=True),
    # Google publishes "Chrome/W.X.Y.Z" (the current Chrome version); a concrete version is filled in.
    Bot('Google-Agent', 'Google', USER, 'Agents on Google infrastructure that browse and act for a user',
        'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko; compatible; Google-Agent; '
        '+https://developers.google.com/crawling/docs/crawlers-fetchers/google-agent) Chrome/137.0.0.0 Safari/537.36', True,
        source=SRC_GOOGLE_USER, robots_token=False, browser=True),
    Bot('Google-GeminiNotebook', 'Google', USER, 'Pages Gemini Notebook (formerly NotebookLM) reads as a user\'s sources',
        'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/137.0.0.0 Safari/537.36 '
        '(compatible; Google-GeminiNotebook; +https://developers.google.com/crawling/docs/crawlers-fetchers/google-gemininotebook)', True,
        source=SRC_GOOGLE_USER, robots_token=False),
)

BOTS_BY_TOKEN = {b.token.lower(): b for b in BOTS}
ROBOTS_BOTS = tuple(b for b in BOTS if b.robots_token)  # bots that get a robots.txt verdict
LIVE_TEST_BOTS = tuple(b for b in BOTS if b.live_test and b.user_agent)
KEY_SEARCH_TOKENS = tuple(b.token for b in ROBOTS_BOTS if b.key and b.purpose in (SEARCH, USER))
