using System;
using System.IO;
using System.Linq;
using System.Speech.Recognition;
using System.Speech.AudioFormat;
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
        bool stream = args.Length == 1 && args[0] == "--test-stream";
        string stage = "ENGINE";
        try {
            int input = args.Length == 2 ? int.Parse(args[1]) : -1;
            if (args.Length == 2 && (args[0]=="--pcm" || args[0]=="--fixture")) {
                stage="MIC";
                using (var wave = new MemoryStream()) {
                    bool testAudio=args[0]=="--fixture";
                    if (testAudio) {
                        var fmt=new SpeechAudioFormatInfo(16000, AudioBitsPerSample.Sixteen, AudioChannel.Mono);
                        using (var voice=new SpeechSynthesizer()) {
                            voice.SetOutputToAudioStream(wave,fmt);
                            var p = new PromptBuilder();
                            p.AppendBreak(TimeSpan.FromMilliseconds(300));
                            if (input == -2) {
                                p.AppendText("Search YouTube for Java tutorials.");
                                p.AppendBreak(TimeSpan.FromSeconds(2.5));
                                p.AppendText("Confirm search.");
                            } else {
                            p.AppendText("Open Chrome.");
                            p.AppendBreak(TimeSpan.FromSeconds(1.3));
                            p.AppendText("Open YouTube.");
                            p.AppendBreak(TimeSpan.FromSeconds(1));
                            p.AppendText("Open YouTube in Chrome.");
                            }
                            p.AppendBreak(TimeSpan.FromSeconds(1));
                            voice.Speak(p);
                            voice.SetOutputToNull();
                        }
                        wave.Position=0;
                    }
                    using (var source=new MicStream(input, testAudio ? wave : null, s=>{}))
                    using (var output=Console.OpenStandardOutput()) {
                        byte[] block=new byte[640];
                        while (source.Read(block,0,block.Length)==block.Length) {
                            output.Write(block,0,block.Length);
                            output.Flush();
                            if (testAudio && input == -2) Thread.Sleep(20);
                        }
                    }
                }
                return 0;
            }
            if (args.Length == 2 && args[0]=="--playback") {
                stage="MIC";
                using (var mic=new MicStream(input,null,Emit)) mic.PlaybackTest();
                return 0;
            }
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
                var grammar = new Grammar(builder);
                engine.LoadGrammar(grammar);
                // Keep the short everyday phrases prominent even in a large catalog.
                var favorites = vocabulary.Where(x => new [] {"launch chrome", "launch google chrome", "launch youtube", "launch you tube", "open chrome", "open google chrome",
                    "open youtube", "open you tube", "open downloads", "stop listening"}.Contains(x)).ToArray();
                if (!test && favorites.Length > 0) {
                    var fast = new GrammarBuilder();
                    fast.Culture = info.Culture;
                    fast.Append(new Choices(favorites));
                    engine.LoadGrammar(new Grammar(fast) { Priority = 2 });
                }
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
                var format=new SpeechAudioFormatInfo(16000, AudioBitsPerSample.Sixteen, AudioChannel.Mono);
                if (stream) {
                    stage = "SYNTH";
                    using (var voice = new SpeechSynthesizer()) {
                        voice.SetOutputToAudioStream(wave,format);
                        var prompt = new PromptBuilder();
                        prompt.AppendText("Open Chrome.");
                        prompt.AppendBreak(TimeSpan.FromSeconds(1.3));
                        prompt.AppendText("Open YouTube.");
                        prompt.AppendBreak(TimeSpan.FromSeconds(1));
                        voice.Speak(prompt);
                        voice.SetOutputToNull();
                    }
                    wave.Position = 0;
                    Emit("PCM_BYTES " + wave.Length);
                }
                stage="MIC";
                var source=new MicStream(input,stream ? wave : null,Emit);
                engine.SetInputToAudioStream(source,format);
                var done = new ManualResetEvent(false);
                engine.SpeechRecognitionRejected += (sender,e) => {
                    Emit(e.Result == null || String.IsNullOrWhiteSpace(e.Result.Text) ? "MISS" :
                        "UNSURE " + e.Result.Text.ToLowerInvariant());
                };
                engine.SpeechRecognized += (sender,e) => {
                    string phrase = e.Result.Text.ToLowerInvariant();
                    if (phrase == "stop listening" || e.Result.Confidence >= (favorites.Contains(phrase) ? 0.48f : 0.70f))
                        Emit("HEARD " + phrase);
                    else Emit("UNSURE " + phrase);
                };
                engine.RecognizeCompleted += (sender,e) => { if (stream && e.Error != null) Emit(e.Error.GetType().Name); Emit("ENDED"); done.Set(); };
                engine.RecognizeAsync(RecognizeMode.Multiple);
                Emit("READY " + info.Culture.Name);
                if (stream) return done.WaitOne(20000) ? 0 : 4;
                // Parent closes stdin on cancellation or exit.
                Console.ReadLine();
                engine.RecognizeAsyncCancel();
            }
            return 0;
        } catch (Exception error) { if (args.Length==2 && args[0]=="--pcm") return 6; if (stream) Emit(error.ToString()); Emit(stage); return 1; }
    }
}
