import 'package:flet/flet.dart';

import 'google_auth.dart';
import 'image_capture.dart';
import 'speech_input.dart';

class Extension extends FletExtension {
  @override
  FletService? createService(Control control) {
    switch (control.type) {
      case "SpeechInput":
        return SpeechInputService(control: control);
      case "ImageCapture":
        return ImageCaptureService(control: control);
      case "GoogleAuth":
        return GoogleAuthService(control: control);
      default:
        return null;
    }
  }
}
