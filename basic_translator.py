#!/usr/bin/env python3
"""
Basic translator - continuous streaming like AWS example
"""
import asyncio
import base64
import json
import uuid
import pyaudio
import wave
from datetime import datetime
from aws_sdk_bedrock_runtime.client import BedrockRuntimeClient, InvokeModelWithBidirectionalStreamOperationInput
from aws_sdk_bedrock_runtime.models import InvokeModelWithBidirectionalStreamInputChunk, BidirectionalInputPayloadPart
from aws_sdk_bedrock_runtime.config import Config, HTTPAuthSchemeResolver, SigV4AuthScheme
from smithy_aws_core.identity import EnvironmentCredentialsResolver

INPUT_SAMPLE_RATE = 16000
OUTPUT_SAMPLE_RATE = 24000
CHANNELS = 1
FORMAT = pyaudio.paInt16
CHUNK_SIZE = 1024

class BasicTranslator:
    def __init__(self, target_language='Spanish', region='us-west-2'):
        self.target_language = target_language
        self.region = region
        self.model_id = 'amazon.nova-2-sonic-v1:0'
        self.client = None
        self.stream = None
        self.is_active = False
        self.prompt_name = str(uuid.uuid4())
        self.content_name = str(uuid.uuid4())
        self.audio_content_name = str(uuid.uuid4())
        self.audio_queue = asyncio.Queue()
        self.audio_buffer = []  # Store all audio for saving
        self.output_filename = f"translation_{datetime.now().strftime('%Y%m%d_%H%M%S')}.wav"
        
    def _initialize_client(self):
        config = Config(
            endpoint_uri=f"https://bedrock-runtime.{self.region}.amazonaws.com",
            region=self.region,
            aws_credentials_identity_resolver=EnvironmentCredentialsResolver(),
            auth_scheme_resolver=HTTPAuthSchemeResolver(),
            auth_schemes={"aws.auth#sigv4": SigV4AuthScheme(service="bedrock")}
        )
        self.client = BedrockRuntimeClient(config=config)
    
    async def send_event(self, event_json):
        event = InvokeModelWithBidirectionalStreamInputChunk(
            value=BidirectionalInputPayloadPart(bytes_=event_json.encode('utf-8'))
        )
        await self.stream.input_stream.send(event)
    
    async def start_session(self):
        if not self.client:
            self._initialize_client()
        
        self.stream = await self.client.invoke_model_with_bidirectional_stream(
            InvokeModelWithBidirectionalStreamOperationInput(model_id=self.model_id)
        )
        self.is_active = True
        
        # Session start
        session_start = {
            "event": {
                "sessionStart": {
                    "inferenceConfiguration": {
                        "maxTokens": 1024,
                        "topP": 0.9,
                        "temperature": 0.7
                    },
                    "turnDetectionConfiguration": {
                        "endpointingSensitivity": "HIGH"
                    }
                }
            }
        }
        await self.send_event(json.dumps(session_start))
        
        # Prompt start
        prompt_start = {
            "event": {
                "promptStart": {
                    "promptName": self.prompt_name,
                    "textOutputConfiguration": {
                        "mediaType": "text/plain"
                    },
                    "audioOutputConfiguration": {
                        "mediaType": "audio/lpcm",
                        "sampleRateHertz": 24000,
                        "sampleSizeBits": 16,
                        "channelCount": 1,
                        "voiceId": "matthew",
                        "encoding": "base64",
                        "audioType": "SPEECH"
                    }
                }
            }
        }
        await self.send_event(json.dumps(prompt_start))
        
        # System prompt
        text_content_start = {
            "event": {
                "contentStart": {
                    "promptName": self.prompt_name,
                    "contentName": self.content_name,
                    "type": "TEXT",
                    "interactive": True,
                    "role": "SYSTEM",
                    "textInputConfiguration": {
                        "mediaType": "text/plain"
                    }
                }
            }
        }
        await self.send_event(json.dumps(text_content_start))
        
        system_prompt = f"You are a professional translator. Listen to the user speaking in English and provide ONLY the direct translation in {self.target_language}. Do not add any extra words, greetings, or commentary. Just translate exactly what they say into {self.target_language}. Do not engage in a conversation, only translate what exactly is spoken. If there is silence or no speech, do not say anything. Translate once and stop immediately. Do not repeat words."
        
        text_input = {
            "event": {
                "textInput": {
                    "promptName": self.prompt_name,
                    "contentName": self.content_name,
                    "content": system_prompt
                }
            }
        }
        await self.send_event(json.dumps(text_input))
        
        text_content_end = {
            "event": {
                "contentEnd": {
                    "promptName": self.prompt_name,
                    "contentName": self.content_name
                }
            }
        }
        await self.send_event(json.dumps(text_content_end))
        
        # Start processing responses
        asyncio.create_task(self._process_responses())
    
    async def start_audio_input(self):
        audio_content_start = {
            "event": {
                "contentStart": {
                    "promptName": self.prompt_name,
                    "contentName": self.audio_content_name,
                    "type": "AUDIO",
                    "interactive": True,
                    "role": "USER",
                    "audioInputConfiguration": {
                        "mediaType": "audio/lpcm",
                        "sampleRateHertz": 16000,
                        "sampleSizeBits": 16,
                        "channelCount": 1,
                        "audioType": "SPEECH",
                        "encoding": "base64"
                    }
                }
            }
        }
        await self.send_event(json.dumps(audio_content_start))
    
    async def send_audio_chunk(self, audio_bytes):
        if not self.is_active:
            return
        blob = base64.b64encode(audio_bytes)
        audio_event = {
            "event": {
                "audioInput": {
                    "promptName": self.prompt_name,
                    "contentName": self.audio_content_name,
                    "content": blob.decode('utf-8')
                }
            }
        }
        await self.send_event(json.dumps(audio_event))
    
    async def end_audio_input(self):
        audio_content_end = {
            "event": {
                "contentEnd": {
                    "promptName": self.prompt_name,
                    "contentName": self.audio_content_name
                }
            }
        }
        await self.send_event(json.dumps(audio_content_end))
    
    async def _process_responses(self):
        try:
            while self.is_active:
                output = await self.stream.await_output()
                result = await output[1].receive()
                
                if result.value and result.value.bytes_:
                    response_data = result.value.bytes_.decode('utf-8')
                    json_data = json.loads(response_data)
                    
                    print(f"\n[DEBUG] Event: {json.dumps(json_data, indent=2)}\n")
                    
                    if 'event' in json_data:
                        if 'textOutput' in json_data['event']:
                            text = json_data['event']['textOutput']['content']
                            print(f"Response: {text}")
                        
                        elif 'audioOutput' in json_data['event']:
                            audio_content = json_data['event']['audioOutput']['content']
                            audio_bytes = base64.b64decode(audio_content)
                            print(f"[DEBUG] Audio received: {len(audio_bytes)} bytes")
                            await self.audio_queue.put(audio_bytes)
        except Exception as e:
            print(f"Error: {e}")
        except Exception as e:
            print(f"Error: {e}")
    
    async def play_audio(self):
            p = pyaudio.PyAudio()
            # Increase buffer size for smoother playback
            stream = p.open(
                format=FORMAT, 
                channels=CHANNELS, 
                rate=OUTPUT_SAMPLE_RATE, 
                output=True,
                frames_per_buffer=CHUNK_SIZE * 4  # Larger buffer for smoother playback
            )
            print("[DEBUG] Audio playback started")
            print(f"[INFO] Recording Spanish audio to: {self.output_filename}")
            print("💡 IMPORTANT: Use headphones to prevent echo!\n")
            try:
                while self.is_active:
                    audio_data = await self.audio_queue.get()
                    print(f"[DEBUG] Playing {len(audio_data)} bytes")
                    stream.write(audio_data)
                    self.audio_buffer.append(audio_data)  # Save for WAV file
            finally:
                stream.stop_stream()
                stream.close()
                p.terminate()
                self.save_audio_to_wav()
    
    async def capture_audio(self):
        p = pyaudio.PyAudio()
        stream = p.open(format=FORMAT, channels=CHANNELS, rate=INPUT_SAMPLE_RATE, input=True, frames_per_buffer=CHUNK_SIZE)
        
        print(f"\n🎤 Speak in English (responding in {self.target_language})")
        print("Press Enter to stop...\n")
        
        await self.start_audio_input()
        
        try:
            while self.is_active:
                audio_data = stream.read(CHUNK_SIZE, exception_on_overflow=False)
                await self.send_audio_chunk(audio_data)
                await asyncio.sleep(0.01)
        finally:
            stream.stop_stream()
            stream.close()
            p.terminate()
            await self.end_audio_input()
    
    async def end_session(self):
        if not self.is_active:
            return
        
        prompt_end = {
            "event": {
                "promptEnd": {
                    "promptName": self.prompt_name
                }
            }
        }
        await self.send_event(json.dumps(prompt_end))
        
        session_end = {
            "event": {
                "sessionEnd": {}
            }
        }
        await self.send_event(json.dumps(session_end))
        
        await self.stream.input_stream.close()
        self.is_active = False
    
    def save_audio_to_wav(self):
        """Save all recorded Spanish audio to a WAV file"""
        if not self.audio_buffer:
            print("[INFO] No audio to save")
            return
        
        try:
            with wave.open(self.output_filename, 'wb') as wav_file:
                wav_file.setnchannels(CHANNELS)
                wav_file.setsampwidth(2)  # 16-bit audio
                wav_file.setframerate(OUTPUT_SAMPLE_RATE)
                
                # Write all audio data
                for audio_chunk in self.audio_buffer:
                    wav_file.writeframes(audio_chunk)
            
            print(f"\n✓ Spanish audio saved to: {self.output_filename}")
            print(f"  Duration: ~{len(self.audio_buffer) * len(self.audio_buffer[0]) / OUTPUT_SAMPLE_RATE / 2:.1f} seconds")
        except Exception as e:
            print(f"[ERROR] Failed to save audio: {e}")

async def main():
    print("Nova Sonic Basic Translator [DEBUG MODE]")
    print("=" * 50)
    lang = input("Target language [Spanish]: ").strip() or "Spanish"
    
    print("\n[DEBUG] Initializing translator...")
    translator = BasicTranslator(target_language=lang)
    
    print("[DEBUG] Starting session...")
    await translator.start_session()
    print("[DEBUG] Session started")
    
    print("[DEBUG] Starting playback task...")
    playback_task = asyncio.create_task(translator.play_audio())
    
    print("[DEBUG] Starting capture task...")
    capture_task = asyncio.create_task(translator.capture_audio())
    
    await asyncio.get_event_loop().run_in_executor(None, input)
    
    print("\n[DEBUG] Stopping...")
    translator.is_active = False
    for task in [playback_task, capture_task]:
        if not task.done():
            task.cancel()
    await asyncio.gather(playback_task, capture_task, return_exceptions=True)
    await translator.end_session()
    print("✓ Session ended")

if __name__ == "__main__":
    asyncio.run(main())
