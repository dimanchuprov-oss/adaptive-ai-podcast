# RAG pipeline

`MaterialIngestion` сохраняет документ, извлекает текст, делит его на chunks и добавляет `course_id`, `document_id`, `page_number/locator`, `section_title`, `indexing_version`. `RAGService` выполняет гибридный поиск и фильтрацию по ACL.

TODO: выбрать embedding-модель, добавить eval-набор вопросов и метрики groundedness/recall.
