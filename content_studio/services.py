"""
Content generation services.

Works completely offline and without paid API keys using deterministic templates.
Includes a clean optional provider interface for future environment-configured AI usage.
"""
from __future__ import annotations

import json
import urllib.error
import urllib.request
from dataclasses import dataclass

from django.conf import settings


@dataclass
class GeneratedContent:
    subject_line: str
    body: str
    generation_source: str
    provider_label: str
    notice: str


class BaseContentProvider:
    """Abstract interface for content draft generators."""

    def is_configured(self) -> bool:
        return False

    def generate(
        self,
        *,
        business_name: str,
        content_type: str,
        topic: str,
        audience: str = "",
        tone: str = "friendly",
        key_benefit: str = "",
        call_to_action: str = "",
        keywords: str = "",
        product_price: str = "",
        link_url: str = "",
    ) -> GeneratedContent:
        raise NotImplementedError


class DeterministicTemplateProvider(BaseContentProvider):
    """
    Rule-based deterministic writing templates.
    Requires no external API key and never claims to be AI-generated.
    """

    TONE_OPENERS = {
        "friendly": "Good news from",
        "professional": "Introducing an update from",
        "informative": "Helpful spotlight from",
        "warm": "From our local team at",
        "urgent": "Limited-time update from",
    }

    def is_configured(self) -> bool:
        return True

    def generate(
        self,
        *,
        business_name: str,
        content_type: str,
        topic: str,
        audience: str = "",
        tone: str = "friendly",
        key_benefit: str = "",
        call_to_action: str = "",
        keywords: str = "",
        product_price: str = "",
        link_url: str = "",
    ) -> GeneratedContent:
        biz = business_name.strip() or "our business"
        topic_clean = topic.strip() or "our featured offer"
        audience_text = (
            f"Designed for {audience.strip()}."
            if audience.strip()
            else "Built with everyday value and reliable service in mind."
        )
        benefit_text = (
            key_benefit.strip()
            or f"Experience thoughtful quality and clear value with {topic_clean}."
        )
        cta_text = call_to_action.strip() or "Reply, visit us, or reach out to learn more."
        price_line = f"Current price: {product_price}." if product_price else ""
        url_line = f"More details: {link_url.strip()}" if link_url.strip() else ""
        keyword_tags = ""
        if keywords.strip():
            tags = [f"#{word.strip().lstrip('#').replace(' ', '')}" for word in keywords.split(",") if word.strip()]
            keyword_tags = " ".join(tags[:6])

        opener = self.TONE_OPENERS.get(tone, "Update from")

        if content_type == "social_post":
            parts = [
                f"{opener} {biz}: {topic_clean}!",
                benefit_text,
                audience_text,
            ]
            if price_line:
                parts.append(price_line)
            parts.append(cta_text)
            if url_line:
                parts.append(url_line)
            if keyword_tags:
                parts.append(keyword_tags)
            subject = ""
            body = "\n\n".join(parts)

        elif content_type == "email":
            subject = f"{topic_clean} — {cta_text}"[:160]
            greeting_audience = audience.strip() or "valued customer"
            lines = [
                f"Hi there ({greeting_audience}),",
                "",
                f"{opener} {biz}: we want to share {topic_clean} with you.",
                "",
                f"Why it helps: {benefit_text}",
            ]
            if price_line:
                lines.extend(["", price_line])
            lines.extend(["", f"Next step: {cta_text}"])
            if url_line:
                lines.append(url_line)
            lines.extend(["", f"Warm regards,\n{biz}"])
            if keywords.strip():
                lines.extend(["", f"Topics: {keywords.strip()}"])
            body = "\n".join(lines)

        elif content_type == "product_description":
            subject = ""
            lines = [
                f"{topic_clean} by {biz}",
                "",
                benefit_text,
                audience_text,
            ]
            if price_line:
                lines.append(price_line)
            lines.extend(["", cta_text])
            if url_line:
                lines.append(url_line)
            if keywords.strip():
                lines.append(f"Highlights: {keywords.strip()}")
            body = "\n".join(lines)

        else:  # announcement
            subject = f"Announcement from {biz}: {topic_clean}"[:160]
            lines = [
                f"{biz} Announcement: {topic_clean}",
                "",
                f"{opener} {biz}: {benefit_text}",
                audience_text,
            ]
            if price_line:
                lines.append(price_line)
            lines.extend(["", f"What to do next: {cta_text}"])
            if url_line:
                lines.append(url_line)
            if keywords.strip():
                lines.append(f"Related keywords: {keywords.strip()}")
            body = "\n".join(lines)

        return GeneratedContent(
            subject_line=subject,
            body=body.strip(),
            generation_source="template",
            provider_label="Built-in Writing Template (No AI API used)",
            notice="Template draft created locally. Edit the text to match your exact voice, pricing, and availability.",
        )


class OptionalExternalAIProvider(BaseContentProvider):
    """
    Optional external AI provider interface configured solely through environment variables.
    Disabled unless AI_PROVIDER_API_KEY and AI_PROVIDER_BASE_URL are explicitly set.
    """

    def __init__(self):
        self.api_key = getattr(settings, "AI_PROVIDER_API_KEY", "").strip()
        self.base_url = getattr(settings, "AI_PROVIDER_BASE_URL", "").strip().rstrip("/")
        self.model = getattr(settings, "AI_PROVIDER_MODEL", "").strip() or "gpt-4o-mini"
        self.timeout = getattr(settings, "AI_PROVIDER_TIMEOUT_SECONDS", 15)

    def is_configured(self) -> bool:
        return bool(self.api_key and self.base_url.startswith("https://"))

    def generate(
        self,
        *,
        business_name: str,
        content_type: str,
        topic: str,
        audience: str = "",
        tone: str = "friendly",
        key_benefit: str = "",
        call_to_action: str = "",
        keywords: str = "",
        product_price: str = "",
        link_url: str = "",
    ) -> GeneratedContent:
        if not self.is_configured():
            fallback = DeterministicTemplateProvider().generate(
                business_name=business_name,
                content_type=content_type,
                topic=topic,
                audience=audience,
                tone=tone,
                key_benefit=key_benefit,
                call_to_action=call_to_action,
                keywords=keywords,
                product_price=product_price,
                link_url=link_url,
            )
            fallback.notice = (
                "No external AI provider is configured; a built-in writing template was used instead."
            )
            return fallback

        prompt = (
            f"Write an honest, concise {content_type.replace('_', ' ')} draft for small business "
            f"'{business_name}'. Topic: {topic}. Audience: {audience or 'general customers'}. "
            f"Tone: {tone}. Key benefit: {key_benefit or 'quality and service'}. "
            f"Call to action: {call_to_action or 'get in touch'}. "
            f"Price note: {product_price or 'not specified'}. Keywords: {keywords or 'none'}. "
            "Do not invent unverified statistics or fake urgency."
        )
        payload = json.dumps(
            {
                "model": self.model,
                "messages": [
                    {
                        "role": "system",
                        "content": "You write truthful, clear small-business marketing drafts.",
                    },
                    {"role": "user", "content": prompt},
                ],
                "temperature": 0.4,
            }
        ).encode("utf-8")

        req = urllib.request.Request(
            f"{self.base_url}/chat/completions",
            data=payload,
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {self.api_key}",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                content = data["choices"][0]["message"]["content"].strip()
                return GeneratedContent(
                    subject_line=topic[:160] if content_type in {"email", "announcement"} else "",
                    body=content,
                    generation_source="ai_provider",
                    provider_label="Configured External AI Provider",
                    notice="Draft returned by your configured AI provider. Verify every claim before publishing.",
                )
        except (urllib.error.URLError, KeyError, IndexError, ValueError, TimeoutError):
            fallback = DeterministicTemplateProvider().generate(
                business_name=business_name,
                content_type=content_type,
                topic=topic,
                audience=audience,
                tone=tone,
                key_benefit=key_benefit,
                call_to_action=call_to_action,
                keywords=keywords,
                product_price=product_price,
                link_url=link_url,
            )
            fallback.notice = (
                "External AI provider was unavailable, so a built-in writing template was used safely."
            )
            return fallback
