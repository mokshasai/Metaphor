"""Shared project constants. No mutable or identifying respondent data lives here."""

APP_NAME = "ConsumerSim"
CHOICES = ("keep", "switch", "buy_less", "stop", "uncertain", "not_exposed", "buy_more")
EVAL_CHOICES = ("keep", "switch", "buy_less", "stop")
CHOICE_LABELS = {
    "keep": "Keep purchasing", "switch": "Switch brand", "buy_less": "Buy less",
    "stop": "Stop purchasing", "uncertain": "Uncertain", "not_exposed": "Not exposed",
    "buy_more": "Buy more",
}
CHOICE_COLORS = {
    "keep": "#20BCA8", "switch": "#F8C06A", "buy_less": "#9F9CFA",
    "stop": "#F37E8A", "uncertain": "#8093A8", "not_exposed": "#4F6278",
    "buy_more": "#6DD6F0",
}
BUDGETS = ["very limited", "limited", "moderate", "comfortable", "very comfortable"]
SOURCE_URLS = {
    "socsci": "https://huggingface.co/datasets/socratesft/SocSci210",
    "socsci_model": "https://huggingface.co/socratesft/socrates-llama3-8b-sft",
    "socsci_paper": "https://arxiv.org/abs/2509.05830",
}
