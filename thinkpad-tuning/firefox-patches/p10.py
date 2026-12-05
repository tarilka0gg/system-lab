#!/usr/bin/env python3
# Patch 10: batch audio demux + decode (fewer cross-thread / IPC round trips).
import sys, os, shutil

root = sys.argv[1]

def edit(rel, pairs):
    p = os.path.join(root, rel)
    s = open(p).read()
    if not os.path.exists(p + ".orig10"):
        shutil.copy(p, p + ".orig10")
    for old, new in pairs:
        if s.count(old) != 1:
            sys.exit(f"{rel}: pattern count {s.count(old)}: {old[:60]!r}")
        s = s.replace(old, new)
    open(p, "w").write(s)

edit("modules/libpref/init/StaticPrefList.yaml", [(
"""# Whether to check the decoder supports recycling.
- name: media.decoder.recycle.enabled
""",
"""# Maximum number of compressed audio samples demuxed and sent to the decoder
# in one go, when the decoder supports batches (remote decoders do). Fewer
# round trips between the media threads and the decoder process means fewer
# wakeups; 1 disables batching.
- name: media.audio.decode-batch-size
  type: RelaxedAtomicUint32
  value: 8
  mirror: always

# Whether to check the decoder supports recycling.
- name: media.decoder.recycle.enabled
""")])

edit("dom/media/MediaFormatReader.cpp", [
("""  auto p = mAudio.mTrackDemuxer->GetSamples(1);
""",
"""  auto p = mAudio.mTrackDemuxer->GetSamples(AudioDemuxBatchSize());
"""),
("""void MediaFormatReader::DoDemuxAudio() {
""",
"""int32_t MediaFormatReader::AudioDemuxBatchSize() const {
  // Only worth it when the decoder takes several samples per request.
  if (!mAudio.mDecoder || !mAudio.mDecoder->CanDecodeBatch() ||
      mAudio.mTimeThreshold.isSome()) {
    return 1;
  }
  return int32_t(std::clamp<uint32_t>(
      StaticPrefs::media_audio_decode_batch_size(), 1, 64));
}

void MediaFormatReader::DoDemuxAudio() {
"""),
("""  LOGV("{} Input:{} (dts:{} kf:{})", TrackTypeToStr(aTrack),
       sample->mTime.ToMicroseconds(), sample->mTimecode.ToMicroseconds(),
       sample->mKeyframe);
  decoder.mNumSamplesInput++;
""",
"""  if (aTrack == TrackInfo::kAudioTrack && DecodeAudioBatch()) {
    return;
  }

  LOGV("{} Input:{} (dts:{} kf:{})", TrackTypeToStr(aTrack),
       sample->mTime.ToMicroseconds(), sample->mTimecode.ToMicroseconds(),
       sample->mKeyframe);
  decoder.mNumSamplesInput++;
"""),
("""media::TimeUnit MediaFormatReader::GetInternalSeekTargetEndTime() const {
""",
"""bool MediaFormatReader::DecodeAudioBatch() {
  MOZ_ASSERT(OnTaskQueue());
  auto& decoder = mAudio;
  if (decoder.mQueuedSamples.Length() < 2 || !decoder.mDecoder->CanDecodeBatch() ||
      decoder.mTimeThreshold.isSome() || decoder.HasPendingDrain()) {
    return false;
  }
  // Take the leading run of plain samples of the current stream. Anything
  // special (stream change, encryption, EOS marker) goes the usual way.
  nsTArray<RefPtr<MediaRawData>> batch;
  for (const RefPtr<MediaRawData>& s : decoder.mQueuedSamples) {
    if (s->mEOS || s->mCrypto.IsEncrypted() ||
        (s->mTrackInfo &&
         s->mTrackInfo->GetID() != decoder.mLastStreamSourceID)) {
      break;
    }
    batch.AppendElement(s);
  }
  const size_t count = batch.Length();
  if (count < 2) {
    return false;
  }
  LOGV("Audio batch input: {} samples from {}", count,
       batch[0]->mTime.ToMicroseconds());
  decoder.mNumSamplesInput += count;
  decoder.mSizeOfQueue += count;
  decoder.mFlushed = false;
  for (const RefPtr<MediaRawData>& s : batch) {
    decoder.StartRecordDecodingPerf(TrackInfo::kAudioTrack, s);
  }
  decoder.mQueuedSamples.RemoveElementsAt(0, count);

  RefPtr<MediaFormatReader> self = this;
  decoder.mDecoder->DecodeBatch(std::move(batch))
      ->Then(
          mTaskQueue, __func__,
          [self, &decoder](MediaDataDecoder::DecodedData&& aResults) mutable {
            decoder.mDecodeRequest.Complete();
            self->NotifyNewOutput(TrackInfo::kAudioTrack, std::move(aResults));
          },
          [self, &decoder](const MediaResult& aError) {
            decoder.mDecodeRequest.Complete();
            self->NotifyError(TrackInfo::kAudioTrack, aError);
          })
      ->Track(decoder.mDecodeRequest);
  return true;
}

media::TimeUnit MediaFormatReader::GetInternalSeekTargetEndTime() const {
"""),
])

edit("dom/media/MediaFormatReader.h", [(
"""  void DoDemuxAudio();
""",
"""  void DoDemuxAudio();
  int32_t AudioDemuxBatchSize() const;
  // Sends the leading queued audio samples to the decoder in one request.
  // Returns false if batching doesn't apply.
  bool DecodeAudioBatch();
""")])

edit("dom/media/mediasource/MediaSourceDemuxer.cpp", [(
"""  RefPtr<SamplesHolder> samples = new SamplesHolder;
  samples->AppendSample(std::move(sample));
  return SamplesPromise::CreateAndResolve(samples, __func__);
}
""",
"""  RefPtr<SamplesHolder> samples = new SamplesHolder;
  RefPtr<TrackInfoSharedPtr> info = sample->mTrackInfo;
  samples->AppendSample(std::move(sample));
  // Hand out more of what is already buffered when asked for it; stop at the
  // first missing sample or stream change, the next request deals with it.
  for (int32_t i = 1; i < aNumSamples; i++) {
    MediaResult result = NS_OK;
    RefPtr<MediaRawData> next =
        mManager->GetSample(mType, MediaSourceDemuxer::EOS_FUZZ, result);
    if (!next) {
      break;
    }
    if (next->mTrackInfo != info || !next->HasValidTime()) {
      mNextSample = Some(std::move(next));
      break;
    }
    samples->AppendSample(std::move(next));
  }
  if (samples->GetSamples().Length() > 1) {
    MutexAutoLock lock(Mutex());
    mLock.ClearCurrentAccess();
    mLock.NoteExclusiveAccess();
    if (mNextRandomAccessPoint <= samples->GetSamples().LastElement()->mTime) {
      mNextRandomAccessPoint = mManager->GetNextRandomAccessPoint(
          mType, MediaSourceDemuxer::EOS_FUZZ);
    }
  }
  return SamplesPromise::CreateAndResolve(samples, __func__);
}
""")])
print("ok")
