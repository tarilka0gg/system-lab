#!/usr/bin/env python3
# Patch 11: join the decoded audio of one batch into a single AudioData, so the
# state machine, audio sink and their task queues handle one chunk per batch
# instead of one per 20 ms packet.
import sys, os, shutil

root = sys.argv[1]

def edit(rel, pairs):
    p = os.path.join(root, rel)
    s = open(p).read()
    if not os.path.exists(p + ".orig11"):
        shutil.copy(p, p + ".orig11")
    for old, new in pairs:
        if s.count(old) != 1:
            sys.exit(f"{rel}: pattern count {s.count(old)}: {old[:60]!r}")
        s = s.replace(old, new)
    open(p, "w").write(s)

edit("dom/media/MediaFormatReader.cpp", [
("""          [self, &decoder](MediaDataDecoder::DecodedData&& aResults) mutable {
            decoder.mDecodeRequest.Complete();
            self->NotifyNewOutput(TrackInfo::kAudioTrack, std::move(aResults));
          },""",
"""          [self, &decoder](MediaDataDecoder::DecodedData&& aResults) mutable {
            decoder.mDecodeRequest.Complete();
            const size_t before = aResults.Length();
            JoinAudio(aResults);
            const size_t joined = before - aResults.Length();
            // One input sample is counted per output in the queue size.
            decoder.mSizeOfQueue -= std::min<size_t>(joined, decoder.mSizeOfQueue);
            self->NotifyNewOutput(TrackInfo::kAudioTrack, std::move(aResults));
          },"""),
("""bool MediaFormatReader::DecodeAudioBatch() {
""",
"""// Joins runs of contiguous decoded audio with the same format into one
// AudioData each.
static void JoinAudio(MediaDataDecoder::DecodedData& aResults) {
  if (aResults.Length() < 2) {
    return;
  }
  MediaDataDecoder::DecodedData out;
  size_t i = 0;
  while (i < aResults.Length()) {
    size_t j = i + 1;
    AudioData* first = aResults[i]->As<AudioData>();
    if (aResults[i]->mType == MediaData::Type::AUDIO_DATA &&
        first->Frames() > 0) {
      size_t frames = first->Frames();
      TimeUnit end = first->GetEndTime();
      for (; j < aResults.Length(); j++) {
        if (aResults[j]->mType != MediaData::Type::AUDIO_DATA) {
          break;
        }
        AudioData* a = aResults[j]->As<AudioData>();
        // Contiguous within one frame, same format, bounded size.
        TimeUnit gap = a->mTime - end;
        if (a->mChannels != first->mChannels || a->mRate != first->mRate ||
            a->mChannelMap != first->mChannelMap || a->Frames() == 0 ||
            !gap.IsValid() ||
            std::abs(gap.ToMicroseconds()) * int64_t(first->mRate) >
                1000000 ||
            frames + a->Frames() > first->mRate) {
          break;
        }
        frames += a->Frames();
        end = a->GetEndTime();
      }
    }
    if (j - i < 2) {
      out.AppendElement(std::move(aResults[i]));
      i++;
      continue;
    }
    AlignedAudioBuffer buf;
    size_t total = 0;
    for (size_t k = i; k < j; k++) {
      total += aResults[k]->As<AudioData>()->Data().Length();
    }
    if (!buf.SetLength(total)) {
      for (size_t k = i; k < j; k++) {
        out.AppendElement(std::move(aResults[k]));
      }
      i = j;
      continue;
    }
    AudioDataValue* dst = buf.Data();
    for (size_t k = i; k < j; k++) {
      Span<AudioDataValue> src = aResults[k]->As<AudioData>()->Data();
      PodCopy(dst, src.Elements(), src.Length());
      dst += src.Length();
    }
    RefPtr<AudioData> joined =
        new AudioData(first->mOffset, first->mTime, std::move(buf),
                      first->mChannels, first->mRate, first->mChannelMap);
    joined->mTimecode = first->mTimecode;
    joined->mKeyframe = first->mKeyframe;
    out.AppendElement(std::move(joined));
    i = j;
  }
  aResults = std::move(out);
}

bool MediaFormatReader::DecodeAudioBatch() {
"""),
])
print("ok")
