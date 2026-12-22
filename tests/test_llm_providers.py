from types import SimpleNamespace

import pytest
from pydantic import BaseModel

from thechef import config
from thechef.libs.llm import LLMError, OpenAILLM, StructuredLLM, make_llm, to_openai_input

AI_VARS = ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "OPENAI_API_KEY", "THECHEF_AI_PROVIDER")


@pytest.fixture
def env(monkeypatch):
    for name in AI_VARS:
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setattr(config, "_load_dotenv", lambda path: None)
    return monkeypatch


@pytest.mark.parametrize("keys, expected", [
    ({}, None),
    ({"OPENAI_API_KEY": "sk-x"}, "openai"),
    ({"ANTHROPIC_API_KEY": "sk-ant-x"}, "anthropic"),
    ({"ANTHROPIC_API_KEY": "sk-ant-x", "OPENAI_API_KEY": "sk-x"}, "anthropic"),
    ({"ANTHROPIC_API_KEY": "sk-ant-x", "OPENAI_API_KEY": "sk-x", "THECHEF_AI_PROVIDER": "openai"}, "openai"),
    ({"ANTHROPIC_API_KEY": "sk-ant-x", "THECHEF_AI_PROVIDER": "openai"}, None),
])
def test_provider_follows_keys(env, keys, expected):
    for name, value in keys.items():
        env.setenv(name, value)
    s = config.Settings.from_env()
    assert s.ai_provider == expected
    assert s.ai_enabled is (expected is not None)
    llm = make_llm(s)
    assert type(llm) is {None: type(None), "openai": OpenAILLM, "anthropic": StructuredLLM}[expected]


def test_content_blocks_convert_to_openai_input():
    assert to_openai_input("hello") == "hello"
    blocks = [{"type": "image", "source": {"type": "base64", "media_type": "image/png", "data": "QUJD"}},
              {"type": "text", "text": "What is this?"}]
    assert to_openai_input(blocks) == [{"role": "user", "content": [
        {"type": "input_image", "image_url": "data:image/png;base64,QUJD"},
        {"type": "input_text", "text": "What is this?"},
    ]}]


class Answer(BaseModel):
    kcal: int


class FakeResponses:
    def __init__(self, response):
        self.response, self.kwargs = response, None

    async def parse(self, **kwargs):
        self.kwargs = kwargs
        return self.response


def fake_openai(status="completed", parsed=None, refusal=False):
    content = [SimpleNamespace(type="refusal")] if refusal else [SimpleNamespace(type="output_text")]
    response = SimpleNamespace(status=status, output=[SimpleNamespace(type="message", content=content)],
                               output_parsed=parsed)
    return SimpleNamespace(responses=FakeResponses(response))


async def test_openai_parse_returns_schema_object():
    client = fake_openai(parsed=Answer(kcal=250))
    result = await OpenAILLM("gpt-5.5", client=client).parse("an apple", Answer, effort="low")
    assert result == Answer(kcal=250)
    assert client.responses.kwargs["text_format"] is Answer
    assert client.responses.kwargs["reasoning"] == {"effort": "low"}


@pytest.mark.parametrize("client, message", [
    (fake_openai(refusal=True), "declined"),
    (fake_openai(status="incomplete", parsed=Answer(kcal=1)), "incomplete"),
    (fake_openai(parsed=None), "incomplete"),
])
async def test_openai_failures_become_friendly_errors(client, message):
    with pytest.raises(LLMError, match=message):
        await OpenAILLM("gpt-5.5", client=client).parse("x", Answer)
