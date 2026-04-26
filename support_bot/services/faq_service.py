from __future__ import annotations

from uuid import uuid4

from support_bot.domain.models import FAQ
from support_bot.storage.interface import IStorage


class FAQService:
    def __init__(self, storage: IStorage) -> None:
        self.storage = storage
        self._cache: list[FAQ] = []

    async def load_cache(self) -> None:
        self._cache = await self.storage.list_faq()

    @property
    def cache(self) -> list[FAQ]:
        return list(self._cache)

    def categories(self) -> list[str]:
        return sorted({item.category for item in self._cache})

    def by_category(self, category: str) -> list[FAQ]:
        return [item for item in self._cache if item.category == category]

    def get(self, faq_id: str) -> FAQ | None:
        return next((item for item in self._cache if item.id == faq_id), None)

    def search(self, query: str) -> list[FAQ]:
        return [item for item in self._cache if item.matches_query(query)]

    async def add_faq(
        self,
        question: str,
        answer: str,
        category: str,
        keywords: list[str],
    ) -> FAQ:
        faq = FAQ(
            id=str(uuid4()),
            question=question.strip(),
            answer=answer.strip(),
            category=category.strip(),
            keywords=[keyword.strip().lower() for keyword in keywords if keyword.strip()],
        )
        await self.storage.save_faq(faq)
        await self.load_cache()
        return faq

    async def update_faq(
        self,
        faq_id: str,
        *,
        question: str | None = None,
        answer: str | None = None,
        category: str | None = None,
        keywords: list[str] | None = None,
    ) -> FAQ | None:
        faq = self.get(faq_id)
        if faq is None:
            return None

        updated = FAQ(
            id=faq.id,
            question=question.strip() if question is not None else faq.question,
            answer=answer.strip() if answer is not None else faq.answer,
            category=category.strip() if category is not None else faq.category,
            keywords=[
                keyword.strip().lower()
                for keyword in (keywords if keywords is not None else faq.keywords)
                if keyword.strip()
            ],
        )
        await self.storage.save_faq(updated)
        await self.load_cache()
        return updated
