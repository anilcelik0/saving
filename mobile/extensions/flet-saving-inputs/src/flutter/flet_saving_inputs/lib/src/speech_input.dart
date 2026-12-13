import 'package:flet/flet.dart';
import 'package:flutter/widgets.dart';
import 'package:speech_to_text/speech_recognition_error.dart';
import 'package:speech_to_text/speech_recognition_result.dart';
import 'package:speech_to_text/speech_to_text.dart';

/// The phone's speech recognizer (Android SpeechRecognizer via speech_to_text).
class SpeechInputService extends FletService {
  SpeechInputService({required super.control});

  final SpeechToText _speech = SpeechToText();
  bool _ready = false;

  @override
  void init() {
    super.init();
    control.addInvokeMethodListener(_invokeMethod);
  }

  Future<bool> _initialize() async {
    if (_ready) return true;
    _ready = await _speech.initialize(
      onError: (SpeechRecognitionError error) {
        control.triggerEvent("status", {"status": "error", "error": error.errorMsg});
      },
      onStatus: (String status) {
        control.triggerEvent("status", {"status": status, "error": null});
      },
    );
    return _ready;
  }

  Future<dynamic> _invokeMethod(String name, dynamic args) async {
    switch (name) {
      case "initialize":
        return await _initialize();
      case "listen":
        if (!await _initialize()) return false;
        await _speech.listen(
          onResult: (SpeechRecognitionResult result) {
            control.triggerEvent("result", {"text": result.recognizedWords, "final": result.finalResult});
          },
          listenOptions: SpeechListenOptions(
            localeId: args?["locale_id"] as String?,
            listenFor: Duration(seconds: (args?["listen_seconds"] as num?)?.toInt() ?? 60),
            pauseFor: Duration(seconds: (args?["pause_seconds"] as num?)?.toInt() ?? 4),
            partialResults: true,
            cancelOnError: true,
            listenMode: ListenMode.dictation,
          ),
        );
        return true;
      case "stop":
        await _speech.stop();
        return null;
      case "cancel":
        await _speech.cancel();
        return null;
      default:
        throw Exception("Unknown SpeechInput method: $name");
    }
  }

  @override
  void dispose() {
    debugPrint("SpeechInputService(${control.id}).dispose()");
    control.removeInvokeMethodListener(_invokeMethod);
    _speech.cancel();
    super.dispose();
  }
}
