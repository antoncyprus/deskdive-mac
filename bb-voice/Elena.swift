#!/usr/bin/swift
import Foundation
import AVFoundation

guard let voice = AVSpeechSynthesisVoice.speechVoices().first(where: { $0.identifier == "com.apple.ttsbundle.gryphon-neural_Yelena_ru-RU_premium" }),
      let text = String(data: FileHandle.standardInput.readDataToEndOfFile(), encoding: .utf8),
      !text.isEmpty else { exit(2) }
let speaker = AVSpeechSynthesizer()
let phrase = AVSpeechUtterance(string: text)
phrase.voice = voice
phrase.rate = 0.49
speaker.speak(phrase)
let start = Date()
repeat {
    RunLoop.main.run(until: Date().addingTimeInterval(0.05))
} while (speaker.isSpeaking || Date().timeIntervalSince(start) < 0.5) && Date().timeIntervalSince(start) < 89
