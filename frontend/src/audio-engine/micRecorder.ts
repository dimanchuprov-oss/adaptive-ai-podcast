export type RecordedAudio = {
  blob: Blob;
  filename: string;
  contentType: string;
};

export type RecorderHandle = {
  stop: () => Promise<RecordedAudio>;
  cancel: () => void;
};

async function encodeLpcm16k(rawBlob: Blob): Promise<RecordedAudio | null> {
  const AudioCtx = window.AudioContext || (window as unknown as { webkitAudioContext?: typeof AudioContext }).webkitAudioContext;
  if (!AudioCtx || typeof OfflineAudioContext === "undefined") {
    return null;
  }

  const audioCtx = new AudioCtx();
  try {
    const arrayBuffer = await rawBlob.arrayBuffer();
    const decoded = await audioCtx.decodeAudioData(arrayBuffer);
    const targetRate = 16000;
    const targetLength = Math.max(1, Math.ceil(decoded.duration * targetRate));
    const offline = new OfflineAudioContext(1, targetLength, targetRate);
    const source = offline.createBufferSource();
    source.buffer = decoded;
    source.connect(offline.destination);
    source.start(0);
    const rendered = await offline.startRendering();
    const samples = rendered.getChannelData(0);
    const maxSamples = targetRate * 28;
    const sampleCount = Math.min(samples.length, maxSamples);

    const pcm = new Int16Array(sampleCount);
    for (let i = 0; i < sampleCount; i += 1) {
      const clamped = Math.max(-1, Math.min(1, samples[i]));
      pcm[i] = clamped < 0 ? clamped * 0x8000 : clamped * 0x7fff;
    }

    return {
      blob: new Blob([pcm.buffer], { type: "audio/lpcm" }),
      filename: "question.pcm",
      contentType: "audio/lpcm",
    };
  } catch {
    return null;
  } finally {
    await audioCtx.close().catch(() => undefined);
  }
}

export async function startMicRecording(
  onLimitReached?: () => void,
  maxDurationMs = 25000,
): Promise<RecorderHandle> {
  if (!navigator.mediaDevices?.getUserMedia || typeof MediaRecorder === "undefined") {
    throw new Error("Браузер не поддерживает запись с микрофона");
  }

  const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
  const preferredTypes = [
    "audio/ogg;codecs=opus",
    "audio/webm;codecs=opus",
    "audio/webm",
    "audio/mp4",
  ];
  const mimeType = preferredTypes.find((type) => MediaRecorder.isTypeSupported(type));
  const recorder = mimeType ? new MediaRecorder(stream, { mimeType }) : new MediaRecorder(stream);
  const chunks: BlobPart[] = [];

  recorder.ondataavailable = (event) => {
    if (event.data.size > 0) {
      chunks.push(event.data);
    }
  };

  recorder.start();
  const limitTimer =
    onLimitReached && maxDurationMs > 0
      ? window.setTimeout(() => {
          onLimitReached();
        }, maxDurationMs)
      : null;

  const clearLimitTimer = () => {
    if (limitTimer !== null) {
      window.clearTimeout(limitTimer);
    }
  };

  const stopTracks = () => {
    clearLimitTimer();
    for (const track of stream.getTracks()) {
      track.stop();
    }
  };

  return {
    cancel() {
      clearLimitTimer();
      if (recorder.state !== "inactive") {
        recorder.stop();
      }
      stopTracks();
    },
    stop() {
      clearLimitTimer();
      return new Promise<RecordedAudio>((resolve, reject) => {
        recorder.onerror = () => {
          stopTracks();
          reject(new Error("Ошибка записи с микрофона"));
        };
        recorder.onstop = async () => {
          stopTracks();
          const recordedType = recorder.mimeType || "audio/webm";
          const rawBlob = new Blob(chunks, { type: recordedType });
          if (rawBlob.size === 0) {
            reject(new Error("Запись пуста"));
            return;
          }
          const lpcm = await encodeLpcm16k(rawBlob);
          if (lpcm) {
            resolve(lpcm);
            return;
          }
          if (recordedType.includes("ogg")) {
            resolve({
              blob: rawBlob,
              filename: "question.ogg",
              contentType: "audio/ogg",
            });
            return;
          }
          reject(new Error("Не удалось подготовить запись с микрофона в формате 16 кГц LPCM"));
        };
        if (recorder.state === "inactive") {
          stopTracks();
          reject(new Error("Запись уже остановлена"));
          return;
        }
        recorder.stop();
      });
    },
  };
}
