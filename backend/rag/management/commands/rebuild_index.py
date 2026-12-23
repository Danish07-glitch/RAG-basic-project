from django.core.management.base import BaseCommand

from rag import retrieval


class Command(BaseCommand):
    help = "Re-embed every chunk in the database into a fresh FAISS index (after changing the embedding model, for example)."

    def handle(self, *args, **options):
        self.stdout.write("Embedding chunks...")
        count = retrieval.rebuild_index()
        self.stdout.write(self.style.SUCCESS(f"Indexed {count} chunks."))
