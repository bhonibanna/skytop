using System;
using System.IO;
using System.Runtime.InteropServices;
using System.Threading;
using System.Media;
using System.Text;

// The disposable listener process owns the buffers and the waveIn device.
// Poll short PCM blocks; no callbacks or unmanaged pointers into movable arrays.
sealed class MicStream : Stream {
    [StructLayout(LayoutKind.Sequential, Pack=2)]
    struct Format {
        public ushort tag, channels;
        public uint rate, bytes;
        public ushort align, bits, extra;
    }
    [StructLayout(LayoutKind.Sequential)]
    struct Header {
        public IntPtr data;
        public int length, used;
        public IntPtr user;
        public int flags, loops;
        public IntPtr next, reserved;
    }
    [DllImport("winmm.dll")] static extern int waveInOpen(out IntPtr handle, int device, ref Format fmt, IntPtr cb, IntPtr user, int flags);
    [DllImport("winmm.dll")] static extern int waveInPrepareHeader(IntPtr h, IntPtr p, int n);
    [DllImport("winmm.dll")] static extern int waveInAddBuffer(IntPtr h, IntPtr p, int n);
    [DllImport("winmm.dll")] static extern int waveInStart(IntPtr h);
    [DllImport("winmm.dll")] static extern int waveInReset(IntPtr h);
    [DllImport("winmm.dll")] static extern int waveInUnprepareHeader(IntPtr h, IntPtr p, int n);
    [DllImport("winmm.dll")] static extern int waveInClose(IntPtr h);
    readonly int size = Marshal.SizeOf(typeof(Header));
    readonly IntPtr[] slots = new IntPtr[20];
    readonly byte[] block = new byte[640];
    readonly Stream fixture;
    readonly Action<string> emit;
    IntPtr device;
    int slot, offset, available, packets, peak;
    long position;

    static void Check(int status) {
        if (status != 0) throw new IOException("Audio input unavailable");
    }
    public MicStream(int index, Stream sample, Action<string> output) {
        emit = output;
        fixture = sample;
        if (sample != null) return;
        Format fmt = new Format {tag=1, channels=1, rate=16000, bytes=32000, align=2, bits=16};
        Check(waveInOpen(out device, index, ref fmt, IntPtr.Zero, IntPtr.Zero, 0));
        for (int i=0; i<slots.Length; ++i) {
            IntPtr p = slots[i] = Marshal.AllocHGlobal(size+block.Length);
            Header header = new Header { data=IntPtr.Add(p,size), length=block.Length };
            Marshal.StructureToPtr(header,p,false);
            Check(waveInPrepareHeader(device,p,size));
            Check(waveInAddBuffer(device,p,size));
        }
        Check(waveInStart(device));
    }

    int NextBlock() {
        int n;
        if (fixture != null) n = fixture.Read(block,0,block.Length);
        else {
            IntPtr p = slots[slot];
            int start = Environment.TickCount;
            while ((Marshal.ReadInt32(p, (int)Marshal.OffsetOf(typeof(Header),"flags")) & 1)==0) {
                if (unchecked(Environment.TickCount-start)>3000) {
                    emit("STALLED");
                    throw new IOException("No audio buffers");
                }
                Thread.Sleep(4);
            }
            Header header = (Header)Marshal.PtrToStructure(p,typeof(Header));
            n = header.used;
            if (n<=0 || n>block.Length) throw new IOException();
            Marshal.Copy(header.data,block,0,n);
            Check(waveInAddBuffer(device,p,size));
            slot = (slot+1)%slots.Length;
        }
        for (int i=0;i+1<n;i+=2)
            peak = Math.Max(peak, Math.Abs((int)BitConverter.ToInt16(block,i)));
        if (++packets%5==0) {
            emit("PEAK "+peak);
            peak=0;
        }
        return n;
    }
    public override int Read(byte[] buffer,int start,int count) {
        int written=0;
        while (written<count) {
            if (available==0) {
                offset=0;
                available=NextBlock();
                if (available==0) break;
            }
            int n=Math.Min(count-written,available);
            Buffer.BlockCopy(block,offset,buffer,start+written,n);
            offset+=n;
            available-=n;
            written+=n;
            position+=n;
        }
        return written;
    }
    public void PlaybackTest() {
        emit("RECORD");
        byte[] samples=new byte[96000];
        if (Read(samples,0,samples.Length)!=samples.Length) throw new IOException();
        Dispose();
        emit("PLAY");
        using (var wave=new MemoryStream()) {
            var writer=new BinaryWriter(wave);
            writer.Write(Encoding.ASCII.GetBytes("RIFF"));
            writer.Write(36+samples.Length);
            writer.Write(Encoding.ASCII.GetBytes("WAVEfmt "));
            writer.Write(16);
            writer.Write((short)1); writer.Write((short)1);
            writer.Write(16000); writer.Write(32000);
            writer.Write((short)2); writer.Write((short)16);
            writer.Write(Encoding.ASCII.GetBytes("data"));
            writer.Write(samples.Length);
            writer.Write(samples);
            wave.Position=0;
            using (var player=new SoundPlayer(wave)) player.PlaySync();
        }
        emit("PLAYED");
    }
    protected override void Dispose(bool disposing) {
        if (device!=IntPtr.Zero) {
            waveInReset(device);
            foreach (IntPtr p in slots)
                if (p!=IntPtr.Zero && waveInUnprepareHeader(device,p,size)==0) Marshal.FreeHGlobal(p);
            waveInClose(device);
            device=IntPtr.Zero;
        }
        base.Dispose(disposing);
    }
    public override bool CanRead {get{return true;}}
    public override bool CanWrite {get{return false;}}
    public override bool CanSeek {get{return false;}}
    public override long Position {get{return position;} set{Seek(value,SeekOrigin.Begin);}}
    public override long Length {get{return fixture == null ? 32000L*60*60*24 : fixture.Length;}}
    public override long Seek(long n,SeekOrigin origin) {
        long next = origin==SeekOrigin.Begin ? n : (origin==SeekOrigin.Current ? position : Length)+n;
        if (next!=position) throw new NotSupportedException();
        return position;
    }
    public override void SetLength(long n){throw new NotSupportedException();}
    public override void Write(byte[] b,int o,int n){throw new NotSupportedException();}
    public override void Flush(){}
}
