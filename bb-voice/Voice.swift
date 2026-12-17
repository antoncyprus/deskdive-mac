import AppKit
import AVFoundation

final class Voice: NSObject, NSApplicationDelegate {
    let audio = AVAudioEngine()
    let worker = Process()
    let pipe = Pipe()
    var item: NSStatusItem!
    var observers = [NSObjectProtocol]()

    func applicationDidFinishLaunching(_ note: Notification) {
        item = NSStatusBar.system.statusItem(withLength: NSStatusItem.variableLength)
        item.button?.title = "BB · …"
        item.button?.target = self
        item.button?.action = #selector(stop)
        item.button?.toolTip = "Закончить разговор с BB"
        for name in [NSWorkspace.willSleepNotification, NSWorkspace.sessionDidResignActiveNotification,
                     NSWorkspace.screensDidSleepNotification] {
            observers.append(NSWorkspace.shared.notificationCenter.addObserver(forName: name, object: nil,
                queue: .main) { _ in NSApp.terminate(nil) })
        }
        observers.append(DistributedNotificationCenter.default().addObserver(
            forName: Notification.Name("com.apple.screenIsLocked"), object: nil,
            queue: .main) { _ in NSApp.terminate(nil) })
        AVCaptureDevice.requestAccess(for: .audio) { granted in
            DispatchQueue.main.async {
                guard granted else { self.fail("Разреши BB Voice доступ к микрофону в настройках macOS."); return }
                do { try self.start() }
                catch { self.fail("Не удалось запустить звук. Проверь микрофон и аудиовыход.") }
            }
        }
    }

    @objc func stop() { NSApp.terminate(nil) }

    func fail(_ message: String) {
        audio.stop()
        let alert = NSAlert()
        alert.messageText = message
        alert.runModal()
        stop()
    }

    func start() throws {
        let input = audio.inputNode
        try input.setVoiceProcessingEnabled(true)
        // macOS treats the separate speech synthesizer as background audio.
        if #available(macOS 14, *) {
            input.voiceProcessingOtherAudioDuckingConfiguration = .init(
                enableAdvancedDucking: false, duckingLevel: .min)
        }
        let format = input.outputFormat(forBus: 0)
        guard format.channelCount > 0, format.sampleRate > 0, format.commonFormat == .pcmFormatFloat32
        else { fail("Нет доступного входа для голоса."); return }
        let root = FileManager.default.homeDirectoryForCurrentUser.appendingPathComponent(".local")
        worker.executableURL = root.appendingPathComponent("bin/python3")
        worker.arguments = ["-I", root.appendingPathComponent("share/bb-deskdive/voice.py").path,
                            String(Int(format.sampleRate))]
        worker.standardInput = pipe
        worker.terminationHandler = { process in
            DispatchQueue.main.async {
                if process.terminationStatus == 0 { NSApp.terminate(nil) }
                else { self.fail("Разговор остановлен. Проверь GigaAM и доступ к чату BB.") }
            }
        }
        try worker.run()
        let handle = pipe.fileHandleForWriting
        signal(SIGPIPE, SIG_IGN)
        let queue = DispatchQueue(label: "bb.voice.audio")
        input.installTap(onBus: 0, bufferSize: 2048, format: format) { buffer, _ in
            guard let samples = buffer.floatChannelData?[0] else { return }
            let data = Data(bytes: samples, count: Int(buffer.frameLength) * 4)
            queue.async { try? handle.write(contentsOf: data) }
        }
        try audio.start()
        item.button?.title = "🔴 BB"
    }

    func applicationWillTerminate(_ note: Notification) {
        audio.stop()
        if worker.isRunning { worker.terminate() }
    }
}

let app = NSApplication.shared
let delegate = Voice()
app.delegate = delegate
app.setActivationPolicy(.accessory)
app.run()
