# Realtime interaction

Все события имеют `session_id` и `generation_id`. При `session.interrupt` клиент останавливает аудио, backend отменяет задачу провайдера, а обе стороны отбрасывают события старого поколения.

TODO: добавить reconnect/resume с checkpoint, backpressure и бинарный аудиофрейминг.
