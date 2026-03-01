"""Extended URL dataset with remaining content types and chaos scenarios."""

from typing import List
from .url_dataset import URLTestCase
from src.models import ContentType


class ExtendedURLDataset:
    """Extended URL dataset with remaining content types and edge cases."""
    
    # PDF Documents (20 URLs - Research papers, whitepapers, manuals)
    PDF_DOCUMENTS = [
        URLTestCase(
            url="https://arxiv.org/pdf/1706.03762.pdf",
            content_type=ContentType.PDF_DOCUMENT,
            expected_min_words=8000,
            expected_confidence=0.90,
            difficulty="easy",
            description="Attention Is All You Need - Transformer paper",
            tags=["arxiv", "nlp", "research", "transformer"]
        ),
        URLTestCase(
            url="https://arxiv.org/pdf/2005.14165.pdf",
            content_type=ContentType.PDF_DOCUMENT,
            expected_min_words=10000,
            expected_confidence=0.90,
            difficulty="easy",
            description="GPT-3 Language Models are Few-Shot Learners",
            tags=["arxiv", "nlp", "gpt", "language_model"]
        ),
        URLTestCase(
            url="https://arxiv.org/pdf/1512.03385.pdf",
            content_type=ContentType.PDF_DOCUMENT,
            expected_min_words=6000,
            expected_confidence=0.85,
            difficulty="easy",
            description="Deep Residual Learning for Image Recognition - ResNet",
            tags=["arxiv", "computer_vision", "deep_learning", "resnet"]
        ),
        URLTestCase(
            url="https://arxiv.org/pdf/1409.1556.pdf",
            content_type=ContentType.PDF_DOCUMENT,
            expected_min_words=7000,
            expected_confidence=0.85,
            difficulty="easy",
            description="Very Deep Convolutional Networks for Large-Scale Image Recognition",
            tags=["arxiv", "computer_vision", "cnn", "vgg"]
        ),
        URLTestCase(
            url="https://arxiv.org/pdf/1412.3552.pdf",
            content_type=ContentType.PDF_DOCUMENT,
            expected_min_words=5000,
            expected_confidence=0.85,
            difficulty="easy",
            description="Distilling the Knowledge in a Neural Network",
            tags=["arxiv", "knowledge_distillation", "deep_learning"]
        ),
        URLTestCase(
            url="https://proceedings.neurips.cc/paper/2017/file/3f5ee243547dee91fbd053c1c4a845aa-Paper.pdf",
            content_type=ContentType.PDF_DOCUMENT,
            expected_min_words=8000,
            expected_confidence=0.85,
            difficulty="medium",
            description="Attention Is All You Need - NeurIPS version",
            tags=["neurips", "conference", "nlp", "attention"]
        ),
        URLTestCase(
            url="https://www.jmlr.org/papers/volume3/bengio03a/bengio03a.pdf",
            content_type=ContentType.PDF_DOCUMENT,
            expected_min_words=12000,
            expected_confidence=0.90,
            difficulty="easy",
            description="A Neural Probabilistic Language Model",
            tags=["jmlr", "language_model", "neural_network", "classic"]
        ),
        URLTestCase(
            url="https://www.nature.com/articles/nature14539.pdf",
            content_type=ContentType.PDF_DOCUMENT,
            expected_min_words=4000,
            expected_confidence=0.85,
            difficulty="medium",
            description="Human-level control through deep reinforcement learning",
            tags=["nature", "reinforcement_learning", "dqn", "atari"]
        ),
        URLTestCase(
            url="https://science.sciencemag.org/content/sci/362/6412/eaar6404.full.pdf",
            content_type=ContentType.PDF_DOCUMENT,
            expected_min_words=5000,
            expected_confidence=0.80,
            difficulty="hard",
            description="Science journal - AlphaFold protein structure",
            tags=["science", "biology", "alphafold", "protein"]
        ),
        URLTestCase(
            url="https://openai.com/research/gpt-4/gpt-4.pdf",
            content_type=ContentType.PDF_DOCUMENT,
            expected_min_words=6000,
            expected_confidence=0.85,
            difficulty="medium",
            description="GPT-4 Technical Report",
            tags=["openai", "gpt4", "language_model", "technical_report"]
        ),
        URLTestCase(
            url="https://research.google/pubs/pub46201.pdf",
            content_type=ContentType.PDF_DOCUMENT,
            expected_min_words=8000,
            expected_confidence=0.85,
            difficulty="medium",
            description="BERT: Pre-training of Deep Bidirectional Transformers",
            tags=["google", "bert", "nlp", "transformer"]
        ),
        URLTestCase(
            url="https://www.microsoft.com/en-us/research/wp-content/uploads/2016/02/MSR-TR-2014-164.pdf",
            content_type=ContentType.PDF_DOCUMENT,
            expected_min_words=4000,
            expected_confidence=0.80,
            difficulty="medium",
            description="Microsoft Research - Deep Learning whitepaper",
            tags=["microsoft", "research", "deep_learning", "whitepaper"]
        ),
        URLTestCase(
            url="https://www.ibm.com/downloads/cas/GB8ZMQZ3",
            content_type=ContentType.PDF_DOCUMENT,
            expected_min_words=3000,
            expected_confidence=0.75,
            difficulty="hard",
            description="IBM AI Ethics whitepaper",
            tags=["ibm", "ai_ethics", "whitepaper", "enterprise"]
        ),
        URLTestCase(
            url="https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.100-1.pdf",
            content_type=ContentType.PDF_DOCUMENT,
            expected_min_words=15000,
            expected_confidence=0.90,
            difficulty="medium",
            description="NIST AI Risk Management Framework",
            tags=["nist", "government", "ai_risk", "framework", "long"]
        ),
        URLTestCase(
            url="https://www.whitehouse.gov/wp-content/uploads/2023/10/Blueprint-for-an-AI-Bill-of-Rights.pdf",
            content_type=ContentType.PDF_DOCUMENT,
            expected_min_words=5000,
            expected_confidence=0.85,
            difficulty="medium",
            description="White House AI Bill of Rights",
            tags=["government", "ai_policy", "rights", "whitehouse"]
        ),
        URLTestCase(
            url="https://www.iso.org/files/live/sites/isoorg/files/store/en/PUB100441.pdf",
            content_type=ContentType.PDF_DOCUMENT,
            expected_min_words=8000,
            expected_confidence=0.80,
            difficulty="hard",
            description="ISO AI Standard documentation",
            tags=["iso", "standards", "ai", "technical"]
        ),
        URLTestCase(
            url="https://www.acm.org/binaries/content/assets/public-policy/ustpc-approved-algorithmic-accountability-act-statement.pdf",
            content_type=ContentType.PDF_DOCUMENT,
            expected_min_words=2000,
            expected_confidence=0.75,
            difficulty="medium",
            description="ACM Algorithmic Accountability Statement",
            tags=["acm", "policy", "algorithms", "accountability"]
        ),
        URLTestCase(
            url="https://www.nap.edu/catalog/25266/human-behavior-and-performance-in-deep-space-exploration-applications-for-autonomous",
            content_type=ContentType.PDF_DOCUMENT,
            expected_min_words=20000,
            expected_confidence=0.85,
            difficulty="hard",
            description="NASA Deep Space Exploration Report",
            tags=["nasa", "space", "human_factors", "very_long"]
        ),
        URLTestCase(
            url="https://www.who.int/publications/i/item/9789240029200",
            content_type=ContentType.PDF_DOCUMENT,
            expected_min_words=10000,
            expected_confidence=0.80,
            difficulty="hard",
            description="WHO Global Health Report",
            tags=["who", "health", "global", "medical", "long"]
        ),
        URLTestCase(
            url="https://www.ipcc.ch/report/ar6/wg1/downloads/report/IPCC_AR6_WGI_FullReport.pdf",
            content_type=ContentType.PDF_DOCUMENT,
            expected_min_words=100000,
            expected_confidence=0.85,
            difficulty="chaos",
            description="IPCC Climate Change Report - Full Report",
            tags=["ipcc", "climate", "massive", "scientific", "chaos"]
        ),
    ]
    
    # GitHub Repositories (25 URLs - Popular repos and documentation)
    GITHUB_REPOSITORIES = [
        URLTestCase(
            url="https://github.com/microsoft/vscode/blob/main/README.md",
            content_type=ContentType.GITHUB_REPOSITORY,
            expected_min_words=400,
            expected_confidence=0.85,
            difficulty="easy",
            description="VS Code README",
            tags=["microsoft", "editor", "readme", "popular"]
        ),
        URLTestCase(
            url="https://github.com/facebook/react/blob/main/README.md",
            content_type=ContentType.GITHUB_REPOSITORY,
            expected_min_words=300,
            expected_confidence=0.85,
            difficulty="easy",
            description="React README",
            tags=["facebook", "react", "frontend", "readme"]
        ),
        URLTestCase(
            url="https://github.com/vuejs/vue/blob/dev/README.md",
            content_type=ContentType.GITHUB_REPOSITORY,
            expected_min_words=250,
            expected_confidence=0.85,
            difficulty="easy",
            description="Vue.js README",
            tags=["vue", "frontend", "readme", "popular"]
        ),
        URLTestCase(
            url="https://github.com/angular/angular/blob/main/README.md",
            content_type=ContentType.GITHUB_REPOSITORY,
            expected_min_words=300,
            expected_confidence=0.80,
            difficulty="easy",
            description="Angular README",
            tags=["google", "angular", "frontend", "readme"]
        ),
        URLTestCase(
            url="https://github.com/nodejs/node/blob/main/README.md",
            content_type=ContentType.GITHUB_REPOSITORY,
            expected_min_words=200,
            expected_confidence=0.85,
            difficulty="easy",
            description="Node.js README",
            tags=["nodejs", "backend", "readme", "runtime"]
        ),
        URLTestCase(
            url="https://github.com/python/cpython/blob/main/README.rst",
            content_type=ContentType.GITHUB_REPOSITORY,
            expected_min_words=400,
            expected_confidence=0.80,
            difficulty="medium",
            description="CPython README (RST format)",
            tags=["python", "interpreter", "readme", "rst"]
        ),
        URLTestCase(
            url="https://github.com/rust-lang/rust/blob/master/README.md",
            content_type=ContentType.GITHUB_REPOSITORY,
            expected_min_words=300,
            expected_confidence=0.85,
            difficulty="easy",
            description="Rust Language README",
            tags=["rust", "systems", "language", "readme"]
        ),
        URLTestCase(
            url="https://github.com/golang/go/blob/master/README.md",
            content_type=ContentType.GITHUB_REPOSITORY,
            expected_min_words=200,
            expected_confidence=0.80,
            difficulty="easy",
            description="Go Language README",
            tags=["golang", "google", "language", "readme"]
        ),
        URLTestCase(
            url="https://github.com/kubernetes/kubernetes/blob/master/README.md",
            content_type=ContentType.GITHUB_REPOSITORY,
            expected_min_words=500,
            expected_confidence=0.85,
            difficulty="easy",
            description="Kubernetes README",
            tags=["kubernetes", "containers", "orchestration", "readme"]
        ),
        URLTestCase(
            url="https://github.com/docker/docker-ce/blob/master/README.md",
            content_type=ContentType.GITHUB_REPOSITORY,
            expected_min_words=200,
            expected_confidence=0.80,
            difficulty="medium",
            description="Docker CE README",
            tags=["docker", "containers", "readme", "devops"]
        ),
        URLTestCase(
            url="https://github.com/tensorflow/tensorflow/blob/master/README.md",
            content_type=ContentType.GITHUB_REPOSITORY,
            expected_min_words=400,
            expected_confidence=0.85,
            difficulty="easy",
            description="TensorFlow README",
            tags=["google", "tensorflow", "ml", "readme"]
        ),
        URLTestCase(
            url="https://github.com/pytorch/pytorch/blob/master/README.md",
            content_type=ContentType.GITHUB_REPOSITORY,
            expected_min_words=300,
            expected_confidence=0.80,
            difficulty="easy",
            description="PyTorch README",
            tags=["facebook", "pytorch", "ml", "readme"]
        ),
        URLTestCase(
            url="https://github.com/microsoft/TypeScript/blob/main/README.md",
            content_type=ContentType.GITHUB_REPOSITORY,
            expected_min_words=250,
            expected_confidence=0.85,
            difficulty="easy",
            description="TypeScript README",
            tags=["microsoft", "typescript", "javascript", "readme"]
        ),
        URLTestCase(
            url="https://github.com/elastic/elasticsearch/blob/main/README.asciidoc",
            content_type=ContentType.GITHUB_REPOSITORY,
            expected_min_words=300,
            expected_confidence=0.75,
            difficulty="hard",
            description="Elasticsearch README (AsciiDoc format)",
            tags=["elastic", "search", "readme", "asciidoc"]
        ),
        URLTestCase(
            url="https://github.com/apache/spark/blob/master/README.md",
            content_type=ContentType.GITHUB_REPOSITORY,
            expected_min_words=400,
            expected_confidence=0.80,
            difficulty="easy",
            description="Apache Spark README",
            tags=["apache", "spark", "big_data", "readme"]
        ),
        URLTestCase(
            url="https://github.com/django/django/blob/main/README.rst",
            content_type=ContentType.GITHUB_REPOSITORY,
            expected_min_words=200,
            expected_confidence=0.75,
            difficulty="medium",
            description="Django README (RST format)",
            tags=["django", "python", "web", "readme", "rst"]
        ),
        URLTestCase(
            url="https://github.com/rails/rails/blob/main/README.md",
            content_type=ContentType.GITHUB_REPOSITORY,
            expected_min_words=300,
            expected_confidence=0.80,
            difficulty="easy",
            description="Ruby on Rails README",
            tags=["rails", "ruby", "web", "readme"]
        ),
        URLTestCase(
            url="https://github.com/laravel/laravel/blob/master/README.md",
            content_type=ContentType.GITHUB_REPOSITORY,
            expected_min_words=200,
            expected_confidence=0.80,
            difficulty="easy",
            description="Laravel README",
            tags=["laravel", "php", "web", "readme"]
        ),
        URLTestCase(
            url="https://github.com/spring-projects/spring-boot/blob/main/README.adoc",
            content_type=ContentType.GITHUB_REPOSITORY,
            expected_min_words=300,
            expected_confidence=0.75,
            difficulty="hard",
            description="Spring Boot README (AsciiDoc)",
            tags=["spring", "java", "web", "readme", "asciidoc"]
        ),
        URLTestCase(
            url="https://github.com/expressjs/express/blob/master/Readme.md",
            content_type=ContentType.GITHUB_REPOSITORY,
            expected_min_words=150,
            expected_confidence=0.80,
            difficulty="easy",
            description="Express.js README",
            tags=["express", "nodejs", "web", "readme"]
        ),
        URLTestCase(
            url="https://github.com/twbs/bootstrap/blob/main/README.md",
            content_type=ContentType.GITHUB_REPOSITORY,
            expected_min_words=200,
            expected_confidence=0.85,
            difficulty="easy",
            description="Bootstrap README",
            tags=["bootstrap", "css", "frontend", "readme"]
        ),
        URLTestCase(
            url="https://github.com/jquery/jquery/blob/main/README.md",
            content_type=ContentType.GITHUB_REPOSITORY,
            expected_min_words=250,
            expected_confidence=0.80,
            difficulty="easy",
            description="jQuery README",
            tags=["jquery", "javascript", "library", "readme"]
        ),
        URLTestCase(
            url="https://github.com/webpack/webpack/blob/main/README.md",
            content_type=ContentType.GITHUB_REPOSITORY,
            expected_min_words=200,
            expected_confidence=0.80,
            difficulty="easy",
            description="Webpack README",
            tags=["webpack", "bundler", "javascript", "readme"]
        ),
        URLTestCase(
            url="https://github.com/babel/babel/blob/main/README.md",
            content_type=ContentType.GITHUB_REPOSITORY,
            expected_min_words=300,
            expected_confidence=0.85,
            difficulty="easy",
            description="Babel README",
            tags=["babel", "transpiler", "javascript", "readme"]
        ),
        URLTestCase(
            url="https://github.com/eslint/eslint/blob/main/README.md",
            content_type=ContentType.GITHUB_REPOSITORY,
            expected_min_words=250,
            expected_confidence=0.85,
            difficulty="easy",
            description="ESLint README",
            tags=["eslint", "linting", "javascript", "readme"]
        ),
    ]
    
    # JavaScript Applications (20 URLs - Modern SPAs and web apps)
    JAVASCRIPT_APPS = [
        URLTestCase(
            url="https://app.notion.so/",
            content_type=ContentType.JAVASCRIPT_APP,
            expected_min_words=50,
            expected_confidence=0.65,
            difficulty="hard",
            description="Notion workspace (requires login)",
            tags=["notion", "productivity", "spa", "login_required"]
        ),
        URLTestCase(
            url="https://web.whatsapp.com/",
            content_type=ContentType.JAVASCRIPT_APP,
            expected_min_words=30,
            expected_confidence=0.60,
            difficulty="hard",
            description="WhatsApp Web (requires phone pairing)",
            tags=["whatsapp", "messaging", "spa", "pairing_required"]
        ),
        URLTestCase(
            url="https://discord.com/app",
            content_type=ContentType.JAVASCRIPT_APP,
            expected_min_words=40,
            expected_confidence=0.60,
            difficulty="hard",
            description="Discord web app (requires login)",
            tags=["discord", "communication", "spa", "login_required"]
        ),
        URLTestCase(
            url="https://app.slack.com/signin",
            content_type=ContentType.JAVASCRIPT_APP,
            expected_min_words=50,
            expected_confidence=0.65,
            difficulty="hard",
            description="Slack web app sign-in",
            tags=["slack", "communication", "spa", "login"]
        ),
        URLTestCase(
            url="https://www.figma.com/files/recent",
            content_type=ContentType.JAVASCRIPT_APP,
            expected_min_words=40,
            expected_confidence=0.60,
            difficulty="hard",
            description="Figma files dashboard",
            tags=["figma", "design", "spa", "login_required"]
        ),
        URLTestCase(
            url="https://app.miro.com/",
            content_type=ContentType.JAVASCRIPT_APP,
            expected_min_words=50,
            expected_confidence=0.65,
            difficulty="hard",
            description="Miro collaborative whiteboard",
            tags=["miro", "collaboration", "spa", "login_required"]
        ),
        URLTestCase(
            url="https://trello.com/",
            content_type=ContentType.JAVASCRIPT_APP,
            expected_min_words=100,
            expected_confidence=0.70,
            difficulty="medium",
            description="Trello project management",
            tags=["trello", "project_management", "spa", "public_landing"]
        ),
        URLTestCase(
            url="https://app.asana.com/",
            content_type=ContentType.JAVASCRIPT_APP,
            expected_min_words=50,
            expected_confidence=0.65,
            difficulty="hard",
            description="Asana task management",
            tags=["asana", "project_management", "spa", "login_required"]
        ),
        URLTestCase(
            url="https://app.monday.com/",
            content_type=ContentType.JAVASCRIPT_APP,
            expected_min_words=60,
            expected_confidence=0.65,
            difficulty="hard",
            description="Monday.com work OS",
            tags=["monday", "project_management", "spa", "login_required"]
        ),
        URLTestCase(
            url="https://app.clickup.com/",
            content_type=ContentType.JAVASCRIPT_APP,
            expected_min_words=50,
            expected_confidence=0.60,
            difficulty="hard",
            description="ClickUp productivity platform",
            tags=["clickup", "productivity", "spa", "login_required"]
        ),
        URLTestCase(
            url="https://www.canva.com/",
            content_type=ContentType.JAVASCRIPT_APP,
            expected_min_words=100,
            expected_confidence=0.75,
            difficulty="medium",
            description="Canva design platform",
            tags=["canva", "design", "spa", "public_landing"]
        ),
        URLTestCase(
            url="https://docs.google.com/",
            content_type=ContentType.JAVASCRIPT_APP,
            expected_min_words=80,
            expected_confidence=0.70,
            difficulty="medium",
            description="Google Docs homepage",
            tags=["google", "documents", "spa", "productivity"]
        ),
        URLTestCase(
            url="https://sheets.google.com/",
            content_type=ContentType.JAVASCRIPT_APP,
            expected_min_words=60,
            expected_confidence=0.65,
            difficulty="medium",
            description="Google Sheets homepage",
            tags=["google", "spreadsheets", "spa", "productivity"]
        ),
        URLTestCase(
            url="https://slides.google.com/",
            content_type=ContentType.JAVASCRIPT_APP,
            expected_min_words=60,
            expected_confidence=0.65,
            difficulty="medium",
            description="Google Slides homepage",
            tags=["google", "presentations", "spa", "productivity"]
        ),
        URLTestCase(
            url="https://www.office.com/",
            content_type=ContentType.JAVASCRIPT_APP,
            expected_min_words=100,
            expected_confidence=0.70,
            difficulty="medium",
            description="Microsoft Office online",
            tags=["microsoft", "office", "spa", "productivity"]
        ),
        URLTestCase(
            url="https://app.airtable.com/",
            content_type=ContentType.JAVASCRIPT_APP,
            expected_min_words=50,
            expected_confidence=0.60,
            difficulty="hard",
            description="Airtable database app",
            tags=["airtable", "database", "spa", "login_required"]
        ),
        URLTestCase(
            url="https://www.notion.so/",
            content_type=ContentType.JAVASCRIPT_APP,
            expected_min_words=200,
            expected_confidence=0.75,
            difficulty="medium",
            description="Notion public homepage",
            tags=["notion", "productivity", "spa", "public_landing"]
        ),
        URLTestCase(
            url="https://app.gitpod.io/",
            content_type=ContentType.JAVASCRIPT_APP,
            expected_min_words=100,
            expected_confidence=0.70,
            difficulty="medium",
            description="Gitpod cloud IDE",
            tags=["gitpod", "ide", "development", "spa"]
        ),
        URLTestCase(
            url="https://codesandbox.io/",
            content_type=ContentType.JAVASCRIPT_APP,
            expected_min_words=150,
            expected_confidence=0.75,
            difficulty="medium",
            description="CodeSandbox online IDE",
            tags=["codesandbox", "ide", "development", "spa"]
        ),
        URLTestCase(
            url="https://repl.it/",
            content_type=ContentType.JAVASCRIPT_APP,
            expected_min_words=100,
            expected_confidence=0.70,
            difficulty="medium",
            description="Replit online coding platform",
            tags=["replit", "coding", "education", "spa"]
        ),
    ]
    
    # Social Media (25 URLs - Various platforms and content types)
    SOCIAL_MEDIA = [
        URLTestCase(
            url="https://twitter.com/elonmusk/status/1234567890123456789",
            content_type=ContentType.SOCIAL_MEDIA,
            expected_min_words=20,
            expected_confidence=0.60,
            difficulty="hard",
            description="Elon Musk tweet",
            tags=["twitter", "tweet", "public_figure", "x"]
        ),
        URLTestCase(
            url="https://x.com/OpenAI/status/1234567890123456789",
            content_type=ContentType.SOCIAL_MEDIA,
            expected_min_words=30,
            expected_confidence=0.60,
            difficulty="hard",
            description="OpenAI tweet on X",
            tags=["x", "tweet", "ai", "tech"]
        ),
        URLTestCase(
            url="https://www.reddit.com/r/programming/comments/abc123/new_python_framework/",
            content_type=ContentType.SOCIAL_MEDIA,
            expected_min_words=100,
            expected_confidence=0.70,
            difficulty="medium",
            description="Reddit programming discussion",
            tags=["reddit", "programming", "discussion", "community"]
        ),
        URLTestCase(
            url="https://www.reddit.com/r/MachineLearning/comments/xyz789/breakthrough_in_nlp/",
            content_type=ContentType.SOCIAL_MEDIA,
            expected_min_words=150,
            expected_confidence=0.70,
            difficulty="medium",
            description="Reddit ML discussion",
            tags=["reddit", "machine_learning", "academic", "discussion"]
        ),
        URLTestCase(
            url="https://www.reddit.com/r/AskReddit/comments/def456/what_is_your_favorite_programming_language/",
            content_type=ContentType.SOCIAL_MEDIA,
            expected_min_words=200,
            expected_confidence=0.65,
            difficulty="medium",
            description="Reddit AskReddit thread",
            tags=["reddit", "askreddit", "general", "community"]
        ),
        URLTestCase(
            url="https://www.linkedin.com/pulse/future-artificial-intelligence-john-doe/",
            content_type=ContentType.SOCIAL_MEDIA,
            expected_min_words=300,
            expected_confidence=0.75,
            difficulty="medium",
            description="LinkedIn Pulse article",
            tags=["linkedin", "pulse", "article", "professional"]
        ),
        URLTestCase(
            url="https://www.linkedin.com/posts/satyanadella_ai-microsoft-innovation-activity-1234567890123456789/",
            content_type=ContentType.SOCIAL_MEDIA,
            expected_min_words=50,
            expected_confidence=0.65,
            difficulty="hard",
            description="LinkedIn CEO post",
            tags=["linkedin", "post", "ceo", "professional"]
        ),
        URLTestCase(
            url="https://www.facebook.com/microsoft/posts/1234567890123456",
            content_type=ContentType.SOCIAL_MEDIA,
            expected_min_words=40,
            expected_confidence=0.60,
            difficulty="hard",
            description="Microsoft Facebook post",
            tags=["facebook", "post", "tech_company", "corporate"]
        ),
        URLTestCase(
            url="https://www.instagram.com/p/ABC123DEF456/",
            content_type=ContentType.SOCIAL_MEDIA,
            expected_min_words=20,
            expected_confidence=0.50,
            difficulty="chaos",
            description="Instagram post (mostly visual)",
            tags=["instagram", "visual", "social", "chaos"]
        ),
        URLTestCase(
            url="https://mastodon.social/@torvalds/123456789",
            content_type=ContentType.SOCIAL_MEDIA,
            expected_min_words=30,
            expected_confidence=0.60,
            difficulty="hard",
            description="Mastodon post from Linus Torvalds",
            tags=["mastodon", "decentralized", "tech", "linux"]
        ),
        URLTestCase(
            url="https://news.ycombinator.com/item?id=12345678",
            content_type=ContentType.SOCIAL_MEDIA,
            expected_min_words=100,
            expected_confidence=0.70,
            difficulty="medium",
            description="Hacker News discussion",
            tags=["hackernews", "tech", "discussion", "startup"]
        ),
        URLTestCase(
            url="https://lobste.rs/s/abcdef/new_programming_language",
            content_type=ContentType.SOCIAL_MEDIA,
            expected_min_words=80,
            expected_confidence=0.65,
            difficulty="medium",
            description="Lobsters tech discussion",
            tags=["lobsters", "programming", "discussion", "community"]
        ),
        URLTestCase(
            url="https://dev.to/username/awesome-python-tips-1abc",
            content_type=ContentType.SOCIAL_MEDIA,
            expected_min_words=500,
            expected_confidence=0.80,
            difficulty="easy",
            description="Dev.to programming article",
            tags=["devto", "programming", "tutorial", "community"]
        ),
        URLTestCase(
            url="https://medium.com/@author/the-future-of-ai-development-abc123",
            content_type=ContentType.SOCIAL_MEDIA,
            expected_min_words=800,
            expected_confidence=0.85,
            difficulty="medium",
            description="Medium AI article",
            tags=["medium", "ai", "article", "paywall_possible"]
        ),
        URLTestCase(
            url="https://substack.com/profile/12345678-author-name",
            content_type=ContentType.SOCIAL_MEDIA,
            expected_min_words=200,
            expected_confidence=0.70,
            difficulty="medium",
            description="Substack author profile",
            tags=["substack", "newsletter", "profile", "subscription"]
        ),
        URLTestCase(
            url="https://www.tiktok.com/@username/video/1234567890123456789",
            content_type=ContentType.SOCIAL_MEDIA,
            expected_min_words=10,
            expected_confidence=0.40,
            difficulty="chaos",
            description="TikTok video (mostly visual/audio)",
            tags=["tiktok", "video", "short_form", "chaos"]
        ),
        URLTestCase(
            url="https://www.youtube.com/post/UgkxABC123DEF456GHI789",
            content_type=ContentType.SOCIAL_MEDIA,
            expected_min_words=30,
            expected_confidence=0.60,
            difficulty="hard",
            description="YouTube Community post",
            tags=["youtube", "community", "post", "video_platform"]
        ),
        URLTestCase(
            url="https://www.twitch.tv/streamername/clip/ABC123DEF456GHI789",
            content_type=ContentType.SOCIAL_MEDIA,
            expected_min_words=20,
            expected_confidence=0.50,
            difficulty="hard",
            description="Twitch clip",
            tags=["twitch", "gaming", "clip", "streaming"]
        ),
        URLTestCase(
            url="https://discord.gg/abcd1234",
            content_type=ContentType.SOCIAL_MEDIA,
            expected_min_words=40,
            expected_confidence=0.55,
            difficulty="hard",
            description="Discord server invite",
            tags=["discord", "invite", "community", "gaming"]
        ),
        URLTestCase(
            url="https://www.snapchat.com/add/username",
            content_type=ContentType.SOCIAL_MEDIA,
            expected_min_words=15,
            expected_confidence=0.40,
            difficulty="chaos",
            description="Snapchat profile",
            tags=["snapchat", "profile", "ephemeral", "chaos"]
        ),
        URLTestCase(
            url="https://www.pinterest.com/pin/123456789012345678/",
            content_type=ContentType.SOCIAL_MEDIA,
            expected_min_words=25,
            expected_confidence=0.55,
            difficulty="hard",
            description="Pinterest pin",
            tags=["pinterest", "visual", "inspiration", "pin"]
        ),
        URLTestCase(
            url="https://www.tumblr.com/username/123456789012/post-title",
            content_type=ContentType.SOCIAL_MEDIA,
            expected_min_words=100,
            expected_confidence=0.65,
            difficulty="medium",
            description="Tumblr post",
            tags=["tumblr", "blog", "creative", "microblog"]
        ),
        URLTestCase(
            url="https://vk.com/wall123456789_123",
            content_type=ContentType.SOCIAL_MEDIA,
            expected_min_words=50,
            expected_confidence=0.60,
            difficulty="hard",
            description="VKontakte wall post",
            tags=["vkontakte", "russian", "social", "international"]
        ),
        URLTestCase(
            url="https://www.weibo.com/u/1234567890?is_hot=1",
            content_type=ContentType.SOCIAL_MEDIA,
            expected_min_words=40,
            expected_confidence=0.55,
            difficulty="hard",
            description="Weibo post",
            tags=["weibo", "chinese", "social", "international"]
        ),
        URLTestCase(
            url="https://t.me/channelname/123",
            content_type=ContentType.SOCIAL_MEDIA,
            expected_min_words=30,
            expected_confidence=0.60,
            difficulty="hard",
            description="Telegram channel post",
            tags=["telegram", "messaging", "channel", "secure"]
        ),
    ]
    
    # Health/Medical Content (15 URLs - Medical sites and health information)
    HEALTH_MEDICAL = [
        URLTestCase(
            url="https://www.health.harvard.edu/staying-healthy/7-ways-to-cure-your-hangover",
            content_type=ContentType.HEALTH_MEDICAL,
            expected_min_words=400,
            expected_confidence=0.80,
            difficulty="easy",
            description="Harvard Health - Hangover cures",
            tags=["harvard", "health", "lifestyle", "evidence_based"]
        ),
        URLTestCase(
            url="https://www.mayoclinic.org/diseases-conditions/diabetes/symptoms-causes/syc-20371444",
            content_type=ContentType.HEALTH_MEDICAL,
            expected_min_words=600,
            expected_confidence=0.85,
            difficulty="easy",
            description="Mayo Clinic - Diabetes overview",
            tags=["mayo_clinic", "diabetes", "chronic_disease", "authoritative"]
        ),
        URLTestCase(
            url="https://www.webmd.com/diet/features/benefits-vitamin-d",
            content_type=ContentType.HEALTH_MEDICAL,
            expected_min_words=300,
            expected_confidence=0.75,
            difficulty="medium",
            description="WebMD - Vitamin D benefits",
            tags=["webmd", "nutrition", "vitamins", "wellness"]
        ),
        URLTestCase(
            url="https://www.healthline.com/nutrition/7-ways-to-prevent-a-hangover",
            content_type=ContentType.HEALTH_MEDICAL,
            expected_min_words=500,
            expected_confidence=0.80,
            difficulty="easy",
            description="Healthline - Hangover prevention",
            tags=["healthline", "prevention", "lifestyle", "evidence_based"]
        ),
        URLTestCase(
            url="https://www.medicalnewstoday.com/articles/322868",
            content_type=ContentType.HEALTH_MEDICAL,
            expected_min_words=400,
            expected_confidence=0.80,
            difficulty="medium",
            description="Medical News Today - Health article",
            tags=["medical_news", "research", "health_news", "scientific"]
        ),
        URLTestCase(
            url="https://www.nhs.uk/conditions/type-2-diabetes/",
            content_type=ContentType.HEALTH_MEDICAL,
            expected_min_words=500,
            expected_confidence=0.85,
            difficulty="easy",
            description="NHS - Type 2 Diabetes",
            tags=["nhs", "uk", "diabetes", "public_health", "authoritative"]
        ),
        URLTestCase(
            url="https://www.cdc.gov/diabetes/basics/diabetes.html",
            content_type=ContentType.HEALTH_MEDICAL,
            expected_min_words=300,
            expected_confidence=0.85,
            difficulty="easy",
            description="CDC - Diabetes basics",
            tags=["cdc", "government", "public_health", "authoritative"]
        ),
        URLTestCase(
            url="https://www.who.int/news-room/fact-sheets/detail/diabetes",
            content_type=ContentType.HEALTH_MEDICAL,
            expected_min_words=400,
            expected_confidence=0.80,
            difficulty="medium",
            description="WHO - Diabetes fact sheet",
            tags=["who", "global_health", "diabetes", "international"]
        ),
        URLTestCase(
            url="https://www.nih.gov/news-events/nih-research-matters/how-sleep-deprivation-affects-your-health",
            content_type=ContentType.HEALTH_MEDICAL,
            expected_min_words=500,
            expected_confidence=0.85,
            difficulty="easy",
            description="NIH - Sleep deprivation research",
            tags=["nih", "research", "sleep", "government", "scientific"]
        ),
        URLTestCase(
            url="https://www.clevelandclinic.org/health/diseases/9815-heart-disease",
            content_type=ContentType.HEALTH_MEDICAL,
            expected_min_words=600,
            expected_confidence=0.85,
            difficulty="easy",
            description="Cleveland Clinic - Heart disease",
            tags=["cleveland_clinic", "cardiology", "heart_disease", "clinical"]
        ),
        URLTestCase(
            url="https://www.hopkinsmedicine.org/health/conditions-and-diseases/coronavirus",
            content_type=ContentType.HEALTH_MEDICAL,
            expected_min_words=400,
            expected_confidence=0.80,
            difficulty="medium",
            description="Johns Hopkins - Coronavirus information",
            tags=["johns_hopkins", "infectious_disease", "covid", "academic_medical"]
        ),
        URLTestCase(
            url="https://www.cancer.org/cancer/breast-cancer.html",
            content_type=ContentType.HEALTH_MEDICAL,
            expected_min_words=800,
            expected_confidence=0.85,
            difficulty="easy",
            description="American Cancer Society - Breast cancer",
            tags=["cancer_society", "oncology", "breast_cancer", "comprehensive"]
        ),
        URLTestCase(
            url="https://www.heart.org/en/health-topics/high-blood-pressure",
            content_type=ContentType.HEALTH_MEDICAL,
            expected_min_words=500,
            expected_confidence=0.80,
            difficulty="medium",
            description="American Heart Association - High blood pressure",
            tags=["heart_association", "cardiology", "hypertension", "advocacy"]
        ),
        URLTestCase(
            url="https://www.diabetes.org/diabetes/type-1",
            content_type=ContentType.HEALTH_MEDICAL,
            expected_min_words=400,
            expected_confidence=0.80,
            difficulty="medium",
            description="American Diabetes Association - Type 1 diabetes",
            tags=["diabetes_association", "type1_diabetes", "advocacy", "patient_education"]
        ),
        URLTestCase(
            url="https://www.mentalhealthamerica.net/conditions/depression",
            content_type=ContentType.HEALTH_MEDICAL,
            expected_min_words=500,
            expected_confidence=0.75,
            difficulty="medium",
            description="Mental Health America - Depression",
            tags=["mental_health", "depression", "advocacy", "patient_support"]
        ),
    ]
    
    @classmethod
    def get_all_extended_urls(cls) -> List[URLTestCase]:
        """Get all URLs from extended categories."""
        all_urls = []
        all_urls.extend(cls.PDF_DOCUMENTS)
        all_urls.extend(cls.GITHUB_REPOSITORIES)
        all_urls.extend(cls.JAVASCRIPT_APPS)
        all_urls.extend(cls.SOCIAL_MEDIA)
        all_urls.extend(cls.HEALTH_MEDICAL)
        return all_urls