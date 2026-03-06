#!/usr/bin/env python3
"""
Clean GUI wrapper for Nova Sonic Translator
Based on the working basic_translator.py
"""
import tkinter as tk
from tkinter import ttk, scrolledtext, messagebox
from threading import Thread
import sys
import os
import asyncio
import base64
import json
import uuid
import pyaudio
import wave
from datetime import datetime
from queue import Queue
from aws_sdk_bedrock_runtime.client import BedrockRuntimeClient, InvokeModelWithBidirectionalStreamOperationInput
from aws_sdk_bedrock_runtime.models import InvokeModelWithBidirectionalStreamInputChunk, BidirectionalInputPayloadPart
from aws_sdk_bedrock_runtime.config import Config, HTTPAuthSchemeResolver, SigV4AuthScheme
from smithy_aws_core.identity import EnvironmentCredentialsResolver

INPUT_SAMPLE_RATE = 16000
OUTPUT_SAMPLE_RATE = 24000
CHANNELS = 1
FORMAT = pyaudio.paInt16
CHUNK_SIZE = 1024

class Translator:
    """Simple translator using PyAudio callback mode"""
    
    def __init__(self, source_language='English', target_language='Spanish', region='us-west-2', log_callback=None):
        self.source_language = source_language
        self.target_language = target_language
        self.region = region
        self.log = log_callback or print
        self.model_id = 'amazon.nova-2-sonic-v1:0'
        self.client = None
        self.stream = None
        self.is_active = False
        self.prompt_name = str(uuid.uuid4())
        self.content_name = str(uuid.uuid4())
        self.audio_content_name = str(uuid.uuid4())
        
        # Audio queues
        self.playback_queue = Queue()
        self.capture_queue = Queue()
        self.audio_buffer = []
        self.audio_remainder = b''
        self.playback_started = False
        
        # Save to home directory
        home_dir = os.path.expanduser("~")
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        self.output_filename = os.path.join(home_dir, f"translation_{timestamp}.wav")
        
        # PyAudio
        self.pa = pyaudio.PyAudio()
        self.input_stream = None
        self.output_stream = None
        
    def _initialize_client(self):
        self.log("🔧 Initializing AWS client...")
        config = Config(
            endpoint_uri=f"https://bedrock-runtime.{self.region}.amazonaws.com",
            region=self.region,
            aws_credentials_identity_resolver=EnvironmentCredentialsResolver(),
            auth_scheme_resolver=HTTPAuthSchemeResolver(),
            auth_schemes={"aws.auth#sigv4": SigV4AuthScheme(service="bedrock")}
        )
        self.client = BedrockRuntimeClient(config=config)
        self.log("✓ AWS client initialized")
    
    async def send_event(self, event_json):
        event = InvokeModelWithBidirectionalStreamInputChunk(
            value=BidirectionalInputPayloadPart(bytes_=event_json.encode('utf-8'))
        )
        await self.stream.input_stream.send(event)
    
    async def start_session(self):
        if not self.client:
            self._initialize_client()
        
        self.log("📡 Starting session...")
        self.stream = await self.client.invoke_model_with_bidirectional_stream(
            InvokeModelWithBidirectionalStreamOperationInput(model_id=self.model_id)
        )
        self.is_active = True
        
        # Session start
        await self.send_event(json.dumps({
            "event": {
                "sessionStart": {
                    "inferenceConfiguration": {"maxTokens": 1024, "topP": 0.9, "temperature": 0.7},
                    "turnDetectionConfiguration": {"endpointingSensitivity": "HIGH"}
                }
            }
        }))
        
        # Prompt start
        await self.send_event(json.dumps({
            "event": {
                "promptStart": {
                    "promptName": self.prompt_name,
                    "textOutputConfiguration": {"mediaType": "text/plain"},
                    "audioOutputConfiguration": {
                        "mediaType": "audio/lpcm", "sampleRateHertz": 24000,
                        "sampleSizeBits": 16, "channelCount": 1,
                        "voiceId": "matthew", "encoding": "base64", "audioType": "SPEECH"
                    }
                }
            }
        }))
        
        # System prompt
        await self.send_event(json.dumps({
            "event": {
                "contentStart": {
                    "promptName": self.prompt_name, "contentName": self.content_name,
                    "type": "TEXT", "interactive": True, "role": "SYSTEM",
                    "textInputConfiguration": {"mediaType": "text/plain"}
                }
            }
        }))
        
        system_prompt = f"You are a professional translator. Listen to the user speaking in {self.source_language} and provide ONLY the direct translation in {self.target_language}. Do not add any extra words, greetings, or commentary. Just translate exactly what they say from {self.source_language} into {self.target_language}. IMPORTANT: Even if the user asks you a question, do NOT answer it - only translate the question itself into {self.target_language}. Do not engage in a conversation or provide answers. Your only job is to translate words from {self.source_language} to {self.target_language}. If there is silence or no speech, do not say anything. Translate once and stop immediately. Do not repeat words."
        
        await self.send_event(json.dumps({
            "event": {"textInput": {"promptName": self.prompt_name, "contentName": self.content_name, "content": system_prompt}}
        }))
        
        await self.send_event(json.dumps({
            "event": {"contentEnd": {"promptName": self.prompt_name, "contentName": self.content_name}}
        }))
        
        asyncio.create_task(self._process_responses())
        self.log("✓ Session started")
    
    async def start_audio_input(self):
        await self.send_event(json.dumps({
            "event": {
                "contentStart": {
                    "promptName": self.prompt_name, "contentName": self.audio_content_name,
                    "type": "AUDIO", "interactive": True, "role": "USER",
                    "audioInputConfiguration": {
                        "mediaType": "audio/lpcm", "sampleRateHertz": 16000,
                        "sampleSizeBits": 16, "channelCount": 1,
                        "audioType": "SPEECH", "encoding": "base64"
                    }
                }
            }
        }))
    
    async def send_audio_chunk(self, audio_bytes):
        if not self.is_active:
            return
        if not hasattr(self, 'chunks_sent'):
            self.chunks_sent = 0
            self.log("📤 Sending audio to Nova Sonic...")
        self.chunks_sent += 1
        if self.chunks_sent % 100 == 0:
            self.log(f"📤 Sent {self.chunks_sent} chunks")
        blob = base64.b64encode(audio_bytes)
        await self.send_event(json.dumps({
            "event": {"audioInput": {"promptName": self.prompt_name, "contentName": self.audio_content_name, "content": blob.decode('utf-8')}}
        }))
    
    async def end_audio_input(self):
        await self.send_event(json.dumps({
            "event": {"contentEnd": {"promptName": self.prompt_name, "contentName": self.audio_content_name}}
        }))
    
    async def _process_responses(self):
        try:
            self.log("👂 Listening for responses...")
            event_count = 0
            while self.is_active:
                output = await self.stream.await_output()
                result = await output[1].receive()
                
                if result.value and result.value.bytes_:
                    response_data = result.value.bytes_.decode('utf-8')
                    json_data = json.loads(response_data)
                    
                    event_count += 1
                    event_types = list(json_data.get('event', {}).keys())
                    self.log(f"📨 Event #{event_count}: {event_types}")
                    
                    if 'event' in json_data:
                        if 'textOutput' in json_data['event']:
                            text = json_data['event']['textOutput']['content']
                            self.log(f"📝 {text}")
                        
                        elif 'audioOutput' in json_data['event']:
                            audio_content = json_data['event']['audioOutput']['content']
                            audio_bytes = base64.b64decode(audio_content)
                            self.log(f"🔊 Audio: {len(audio_bytes)} bytes")
                            self.playback_queue.put(audio_bytes)
                            self.audio_buffer.append(audio_bytes)
                        
                        elif 'usageEvent' in json_data['event']:
                            usage = json_data['event']['usageEvent']
                            self.log(f"📊 Tokens: {usage.get('totalInputTokens', 0)} in, {usage.get('totalOutputTokens', 0)} out")
                        
                        elif 'error' in json_data['event']:
                            self.log(f"❌ Error: {json_data['event']['error']}")
        except Exception as e:
            self.log(f"❌ Error: {e}")
            import traceback
            self.log(traceback.format_exc())
    
    def _input_callback(self, in_data, frame_count, time_info, status):
        if self.is_active:
            self.capture_queue.put(in_data)
        return (None, pyaudio.paContinue)
    
    def _output_callback(self, in_data, frame_count, time_info, status):
        bytes_needed = frame_count * CHANNELS * 2
        
        if not self.playback_started:
            if self.playback_queue.qsize() < 3:
                return (b'\x00' * bytes_needed, pyaudio.paContinue)
            else:
                self.playback_started = True
        
        output_data = self.audio_remainder
        
        while len(output_data) < bytes_needed:
            if not self.playback_queue.empty():
                chunk = self.playback_queue.get()
                output_data += chunk
            else:
                break
        
        if len(output_data) >= bytes_needed:
            data = output_data[:bytes_needed]
            self.audio_remainder = output_data[bytes_needed:]
            return (data, pyaudio.paContinue)
        elif len(output_data) > 0:
            data = output_data + b'\x00' * (bytes_needed - len(output_data))
            self.audio_remainder = b''
            return (data, pyaudio.paContinue)
        else:
            self.audio_remainder = b''
            return (b'\x00' * bytes_needed, pyaudio.paContinue)
    
    def start_audio_streams(self):
        self.log("🎤 Starting audio...")
        self.playback_started = False
        
        self.input_stream = self.pa.open(
            format=FORMAT, channels=CHANNELS, rate=INPUT_SAMPLE_RATE,
            input=True, frames_per_buffer=CHUNK_SIZE,
            stream_callback=self._input_callback
        )
        
        self.output_stream = self.pa.open(
            format=FORMAT, channels=CHANNELS, rate=OUTPUT_SAMPLE_RATE,
            output=True, frames_per_buffer=CHUNK_SIZE * 4,
            stream_callback=self._output_callback
        )
        
        self.input_stream.start_stream()
        self.output_stream.start_stream()
        self.log("✓ Audio ready")
    
    def stop_audio_streams(self):
        if self.input_stream:
            self.input_stream.stop_stream()
            self.input_stream.close()
        if self.output_stream:
            self.output_stream.stop_stream()
            self.output_stream.close()
        self.pa.terminate()
    
    async def process_audio_input(self):
        await self.start_audio_input()
        try:
            while self.is_active:
                if not self.capture_queue.empty():
                    audio_data = self.capture_queue.get()
                    await self.send_audio_chunk(audio_data)
                await asyncio.sleep(0.01)
        finally:
            await self.end_audio_input()
    
    async def end_session(self):
        if not self.is_active:
            return
        await self.send_event(json.dumps({"event": {"promptEnd": {"promptName": self.prompt_name}}}))
        await self.send_event(json.dumps({"event": {"sessionEnd": {}}}))
        await self.stream.input_stream.close()
        self.is_active = False
    
    def save_audio(self):
        if not self.audio_buffer:
            return
        try:
            with wave.open(self.output_filename, 'wb') as wav_file:
                wav_file.setnchannels(CHANNELS)
                wav_file.setsampwidth(2)
                wav_file.setframerate(OUTPUT_SAMPLE_RATE)
                for audio_chunk in self.audio_buffer:
                    wav_file.writeframes(audio_chunk)
            self.log(f"✓ Saved: {self.output_filename}")
        except Exception as e:
            self.log(f"⚠️  Save failed: {e}")

class TranslatorApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Nova Sonic Translator")
        self.root.geometry("700x550")
        self.root.resizable(False, False)
        
        self.translator = None
        self.is_running = False
        
        self.check_aws_credentials()
        self.setup_ui()
        
    def check_aws_credentials(self):
        if not os.environ.get('AWS_ACCESS_KEY_ID'):
            response = messagebox.askyesno(
                "AWS Credentials Required",
                "AWS credentials are not configured.\n\n"
                "Would you like to configure them now?"
            )
            if response:
                self.show_aws_config()
        
    def setup_ui(self):
        # Header
        header = tk.Frame(self.root, bg="#4CAF50", height=70)
        header.pack(fill=tk.X)
        header.pack_propagate(False)
        
        tk.Label(header, text="🎤 Nova Sonic Translator", 
                font=("Arial", 22, "bold"), bg="#4CAF50", fg="white").pack(pady=18)
        
        # Content
        content = tk.Frame(self.root, padx=20, pady=15)
        content.pack(fill=tk.BOTH, expand=True)
        
        # Language selection
        lang_frame = tk.Frame(content)
        lang_frame.pack(pady=12)
        
        # Source language
        tk.Label(lang_frame, text="From:", 
                font=("Arial", 12, "bold")).grid(row=0, column=0, padx=8, sticky=tk.W)
        
        self.source_language_var = tk.StringVar(value="English")
        source_dropdown = ttk.Combobox(lang_frame, textvariable=self.source_language_var, 
                                      values=["English", "Spanish", "French", "German", "Italian", "Portuguese", "Hindi"],
                                      state="readonly", width=16, font=("Arial", 11))
        source_dropdown.grid(row=0, column=1, padx=5)
        
        # Arrow
        tk.Label(lang_frame, text="→", 
                font=("Arial", 16, "bold")).grid(row=0, column=2, padx=10)
        
        # Target language
        tk.Label(lang_frame, text="To:", 
                font=("Arial", 12, "bold")).grid(row=0, column=3, padx=8, sticky=tk.W)
        
        self.target_language_var = tk.StringVar(value="Spanish")
        target_dropdown = ttk.Combobox(lang_frame, textvariable=self.target_language_var, 
                                      values=["English", "Spanish", "French", "German", "Italian", "Portuguese", "Hindi"],
                                      state="readonly", width=16, font=("Arial", 11))
        target_dropdown.grid(row=0, column=4, padx=5)
        
        # Region
        region_frame = tk.Frame(content)
        region_frame.pack(pady=8)
        
        tk.Label(region_frame, text="AWS Region:", 
                font=("Arial", 12, "bold")).pack(side=tk.LEFT, padx=8)
        
        self.region_var = tk.StringVar(value="us-west-2")
        region_dropdown = ttk.Combobox(region_frame, textvariable=self.region_var, 
                                      values=["us-west-2", "us-east-1"],
                                      state="readonly", width=16, font=("Arial", 11))
        region_dropdown.pack(side=tk.LEFT, padx=5)
        
        # Buttons
        btn_frame = tk.Frame(content)
        btn_frame.pack(pady=20)
        
        self.start_btn = tk.Button(btn_frame, text="Start Translation", 
                                   command=self.start_translation,
                                   bg="#4CAF50", fg="black", 
                                   font=("Arial", 16, "bold"),
                                   width=18, height=2, cursor="hand2")
        self.start_btn.pack(side=tk.LEFT, padx=8)
        
        self.stop_btn = tk.Button(btn_frame, text="Stop", 
                                  command=self.stop_translation,
                                  bg="#f44336", fg="black", 
                                  font=("Arial", 16, "bold"),
                                  width=18, height=2, 
                                  state=tk.DISABLED, cursor="hand2")
        self.stop_btn.pack(side=tk.LEFT, padx=8)
        
        # AWS Config
        config_frame = tk.Frame(content)
        config_frame.pack(pady=5)
        
        tk.Button(config_frame, text="Configure AWS", 
                 command=self.show_aws_config,
                 bg="#2196F3", fg="black", 
                 font=("Arial", 13, "bold"),
                 width=20, height=1, cursor="hand2").pack()
        
        self.status_label = tk.Label(config_frame, text="", font=("Arial", 9), fg="gray")
        self.status_label.pack(pady=2)
        self.update_aws_status()
        
        # Console
        tk.Label(content, text="Console:", font=("Arial", 12, "bold")).pack(anchor=tk.W, pady=(8, 3))
        
        self.console = scrolledtext.ScrolledText(
            content, height=12, font=("Courier", 10),
            wrap=tk.WORD, bg="#f5f5f5", fg="#333"
        )
        self.console.pack(fill=tk.BOTH, expand=True)
        
        # Footer
        footer = tk.Frame(self.root, bg="#e0e0e0", height=50)
        footer.pack(fill=tk.X, side=tk.BOTTOM)
        footer.pack_propagate(False)
        
        tk.Label(footer, text="💡 Use headphones to prevent echo",
                font=("Arial", 9), bg="#e0e0e0", fg="#555").pack(pady=3)
        tk.Label(footer, text="🎙️ Speak clearly in the source language",
                font=("Arial", 9), bg="#e0e0e0", fg="#555").pack()
        
        sys.stdout = TextRedirector(self.console)
        
    def log(self, message):
        self.console.insert(tk.END, f"{message}\n")
        self.console.see(tk.END)
        self.console.update_idletasks()
    
    def update_aws_status(self):
        if os.environ.get('AWS_ACCESS_KEY_ID'):
            self.status_label.config(text="✓ AWS Configured", fg="green")
        else:
            self.status_label.config(text="⚠ AWS Not Configured", fg="orange")
    
    def show_aws_config(self):
        dialog = tk.Toplevel(self.root)
        dialog.title("Configure AWS")
        dialog.geometry("480x350")
        dialog.resizable(False, False)
        dialog.transient(self.root)
        dialog.grab_set()
        
        x = (dialog.winfo_screenwidth() // 2) - 240
        y = (dialog.winfo_screenheight() // 2) - 175
        dialog.geometry(f"+{x}+{y}")
        
        # Header
        tk.Label(dialog, text="AWS Credentials", 
                font=("Arial", 15, "bold"), bg="#2196F3", fg="white",
                pady=12).pack(fill=tk.X)
        
        # Form
        form = tk.Frame(dialog, padx=25, pady=15)
        form.pack(fill=tk.BOTH, expand=True)
        
        tk.Label(form, text="Enter your AWS credentials:", 
                font=("Arial", 10), fg="gray").pack(anchor=tk.W, pady=(0, 12))
        
        # Access Key
        tk.Label(form, text="Access Key ID:", font=("Arial", 10, "bold")).pack(anchor=tk.W, pady=(3, 1))
        access_entry = tk.Entry(form, font=("Arial", 10), width=45)
        access_entry.pack(anchor=tk.W, pady=(0, 8))
        if os.environ.get('AWS_ACCESS_KEY_ID'):
            access_entry.insert(0, os.environ.get('AWS_ACCESS_KEY_ID'))
        
        # Secret Key
        tk.Label(form, text="Secret Access Key:", font=("Arial", 10, "bold")).pack(anchor=tk.W, pady=(3, 1))
        secret_entry = tk.Entry(form, font=("Arial", 10), width=45, show="*")
        secret_entry.pack(anchor=tk.W, pady=(0, 8))
        if os.environ.get('AWS_SECRET_ACCESS_KEY'):
            secret_entry.insert(0, os.environ.get('AWS_SECRET_ACCESS_KEY'))
        
        # Show password
        show_var = tk.BooleanVar()
        def toggle():
            secret_entry.config(show="" if show_var.get() else "*")
        tk.Checkbutton(form, text="Show Secret Key", variable=show_var,
                      command=toggle, font=("Arial", 8)).pack(anchor=tk.W)
        
        # Region
        tk.Label(form, text="Region:", font=("Arial", 10, "bold")).pack(anchor=tk.W, pady=(10, 1))
        region_var = tk.StringVar(value=os.environ.get('AWS_DEFAULT_REGION', 'us-west-2'))
        ttk.Combobox(form, textvariable=region_var,
                    values=['us-west-2', 'us-east-1'],
                    state="readonly", font=("Arial", 10), width=18).pack(anchor=tk.W, pady=(0, 12))
        
        # Buttons
        btn_frame = tk.Frame(form)
        btn_frame.pack(pady=15)
        
        def save():
            access = access_entry.get().strip()
            secret = secret_entry.get().strip()
            region = region_var.get()
            
            if not access or not secret:
                messagebox.showerror("Error", "Please enter both credentials")
                return
            
            os.environ['AWS_ACCESS_KEY_ID'] = access
            os.environ['AWS_SECRET_ACCESS_KEY'] = secret
            os.environ['AWS_DEFAULT_REGION'] = region
            self.region_var.set(region)
            self.update_aws_status()
            messagebox.showinfo("Success", "AWS credentials configured!")
            dialog.destroy()
        
        tk.Button(btn_frame, text="Save", command=save,
                 bg="#4CAF50", fg="white", font=("Arial", 11, "bold"),
                 width=10, cursor="hand2").pack(side=tk.LEFT, padx=4)
        
        tk.Button(btn_frame, text="Cancel", command=dialog.destroy,
                 bg="#757575", fg="white", font=("Arial", 11, "bold"),
                 width=10, cursor="hand2").pack(side=tk.LEFT, padx=4)
        
    def start_translation(self):
        if self.is_running:
            return
        
        if not os.environ.get('AWS_ACCESS_KEY_ID'):
            response = messagebox.askyesno(
                "AWS Credentials Required",
                "Configure AWS credentials now?"
            )
            if response:
                self.show_aws_config()
            return
        
        self.is_running = True
        self.start_btn.config(state=tk.DISABLED)
        self.stop_btn.config(state=tk.NORMAL)
        self.console.delete(1.0, tk.END)
        
        source = self.source_language_var.get()
        target = self.target_language_var.get()
        
        if source == target:
            messagebox.showwarning("Same Language", "Source and target languages cannot be the same!")
            self.is_running = False
            self.start_btn.config(state=tk.NORMAL)
            self.stop_btn.config(state=tk.DISABLED)
            return
        
        print("=" * 50)
        print(f"{source} → {target} | Region: {self.region_var.get()}")
        print("=" * 50)
        
        Thread(target=self.run_translator, args=(source, target), daemon=False).start()
        
    def stop_translation(self):
        if not self.is_running:
            return
        
        self.is_running = False
        if self.translator:
            self.translator.is_active = False
        
        self.start_btn.config(state=tk.NORMAL)
        self.stop_btn.config(state=tk.DISABLED)
        print("\n✓ Stopped")
        
    def run_translator(self, source_lang, target_lang):
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        
        try:
            self.translator = Translator(source_lang, target_lang, self.region_var.get(), self.log)
            
            async def run():
                await self.translator.start_session()
                self.translator.start_audio_streams()
                print(f"🎙️ Speak in {source_lang}!\n")
                
                input_task = asyncio.create_task(self.translator.process_audio_input())
                
                while self.is_running and self.translator.is_active:
                    await asyncio.sleep(0.1)
                
                self.translator.is_active = False
                input_task.cancel()
                await asyncio.gather(input_task, return_exceptions=True)
                
                self.translator.stop_audio_streams()
                await self.translator.end_session()
                self.translator.save_audio()
            
            loop.run_until_complete(run())
            
        except Exception as e:
            print(f"❌ Error: {e}")
        finally:
            loop.close()
            self.is_running = False
            self.root.after(0, lambda: self.start_btn.config(state=tk.NORMAL))
            self.root.after(0, lambda: self.stop_btn.config(state=tk.DISABLED))

class TextRedirector:
    def __init__(self, widget):
        self.widget = widget
    def write(self, text):
        self.widget.insert(tk.END, text)
        self.widget.see(tk.END)
        self.widget.update_idletasks()
    def flush(self):
        pass

if __name__ == "__main__":
    root = tk.Tk()
    app = TranslatorApp(root)
    root.mainloop()
