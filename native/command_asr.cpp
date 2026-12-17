// One private stdin/stdout channel. Keep weights warm for consecutive commands.
#include "whisper.h"
#include <algorithm>
#include <cstdio>
#include <cstdint>
#include <fcntl.h>
#include <io.h>
#include <string>
#include <vector>

int main(int argc, char **argv) {
    bool hindi = argc==2 && std::string(argv[1])=="--hi";
    _setmode(_fileno(stdin), _O_BINARY);
    auto opts = whisper_context_default_params();
    opts.use_gpu = false;
    auto *ctx = whisper_init_from_file_with_params(hindi ? "speech-hi.bin" : "speech.bin", opts);
    if (!ctx) return 2;
    auto p = whisper_full_default_params(WHISPER_SAMPLING_GREEDY);
    p.n_threads = 2;
    p.language = hindi ? "hi" : "en";
    p.no_context = true;
    p.single_segment = true;
    p.no_timestamps = false;
    p.print_progress = p.print_realtime = p.print_timestamps = false;
    p.temperature_inc = 0;
    p.greedy.best_of = 1;
    p.max_tokens = hindi ? 48 : 24;
    p.suppress_blank = true;
    p.suppress_nst = true;
    puts("READY");
    fflush(stdout);
    uint32_t count;
    while (fread(&count, sizeof(count), 1, stdin)==1) {
        const bool retry = (count & 0x80000000u) != 0;
        count &= 0x7fffffffu;
        if (count < 3200 || count > 80000) return 3;
        std::vector<int16_t> raw(count);
        if (fread(raw.data(),2,count,stdin)!=count) return 4;
        int peak=1;
        for (auto v:raw) peak=std::max(peak, std::abs(int(v)));
        float gain=std::min(35.0f, 24000.0f/peak);
        std::vector<float> pcm(std::max(count+4800u, 24000u), 0.0f);
        for (size_t i=0;i<count;i++) pcm[i]=raw[i]*gain/32768.0f;
        p.audio_ctx = std::max(retry ? 448 : (hindi ? 352 : 256), int(pcm.size()/320)+40);
        if (whisper_full(ctx,p,pcm.data(),int(pcm.size()))) return 5;
        std::string text;
        if (whisper_full_n_segments(ctx)==1) text=whisper_full_get_segment_text(ctx,0);
        for (char &c:text) if ((unsigned char)c<32) c=' ';
        printf("TEXT %s\n",text.c_str());
        fflush(stdout);
    }
    whisper_free(ctx);
}
