using System;
using System.IO;
using System.Linq;
using System.Speech.Recognition;
using System.Speech.Synthesis;
using System.Text;
using System.Threading;

// Only sends local recognition events. This process never executes a command.
class Listener {
    static void Emit(string value) {
        Console.WriteLine(value);
        Console.Out.Flush();
    }
    static int Main(string[] args) {
        Console.OutputEncoding = new UTF8Encoding(false);
        Console.InputEncoding = new UTF8Encoding(false);
        bool test = args.Length == 1 && (args[0] == "--test" || args[0] == "--test-catalog");
        string stage = "ENGINE";
        try {
            var info = SpeechRecognitionEngine.InstalledRecognizers()
                .Where(x => x.Culture.TwoLetterISOLanguageName == "en")
                .OrderByDescending(x => x.Culture.Name == "en-IN").FirstOrDefault();
            if (info == null) { Emit("ENGINE"); return test ? 0 : 2; }
            using (var engine = new SpeechRecognitionEngine(info))
            using (var wave = new MemoryStream()) {
                stage = "GRAMMAR";
                var vocabulary = test && args[0] == "--test" ? new [] {"open notepad","open calculator","stop listening"}
                    : Console.ReadLine().Split('|');
                if (vocabulary.Length > 12000) throw new Exception();
                var builder = new GrammarBuilder();
                builder.Culture = info.Culture;
                builder.Append(new Choices(vocabulary));
                engine.LoadGrammar(new Grammar(builder));
                engine.EndSilenceTimeout = TimeSpan.FromMilliseconds(350);
                if (test) {
                    stage = "SYNTH";
                    using (var voice = new SpeechSynthesizer()) {
                        if (voice.GetInstalledVoices().Count == 0) { Emit("NO_SYNTH"); return 0; }
                        voice.SetOutputToWaveStream(wave);
                        voice.Speak("Open Notepad");
                        voice.SetOutputToNull();
                    }
                    wave.Position = 0;
                    engine.SetInputToWaveStream(wave);
                    var sample = engine.Recognize();
                    Emit(sample == null ? "NO_MATCH" : "TEST " + sample.Text + " " + sample.Confidence);
                    return sample != null && sample.Text == "open notepad" ? 0 : 3;
                }
                stage = "MIC";
                engine.SetInputToDefaultAudioDevice();
                int last = 0;
                engine.AudioLevelUpdated += (sender,e) => {
                    int now = Environment.TickCount;
                    if (unchecked(now-last) >= 100 || now < last) {
                        last = now;
                        Emit("LEVEL " + e.AudioLevel);
                    }
                };
                engine.SpeechRecognitionRejected += (sender,e) => Emit("MISS");
                engine.SpeechRecognized += (sender,e) => {
                    string phrase = e.Result.Text.ToLowerInvariant();
                    if (phrase == "stop listening" || e.Result.Confidence >= 0.70f)
                        Emit("HEARD " + phrase);
                    else Emit("MISS");
                };
                engine.RecognizeCompleted += (sender,e) => Emit("ENDED");
                engine.RecognizeAsync(RecognizeMode.Multiple);
                Emit("READY " + info.Culture.Name);
                // Parent closes stdin on cancellation or exit.
                Console.ReadLine();
                engine.RecognizeAsyncCancel();
            }
            return 0;
        } catch { Emit(stage); return 1; }
    }
}
