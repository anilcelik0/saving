import 'package:flet/flet.dart';
import 'package:image_picker/image_picker.dart';

/// Camera / gallery photo (image_picker); returns the path of a resized JPEG in the app's cache.
class ImageCaptureService extends FletService {
  ImageCaptureService({required super.control});

  final ImagePicker _picker = ImagePicker();

  @override
  void init() {
    super.init();
    control.addInvokeMethodListener(_invokeMethod);
  }

  Future<dynamic> _invokeMethod(String name, dynamic args) async {
    switch (name) {
      case "pick":
        final XFile? file = await _picker.pickImage(
          source: args?["source"] == "gallery" ? ImageSource.gallery : ImageSource.camera,
          maxWidth: (args?["max_width"] as num?)?.toDouble(),
          maxHeight: (args?["max_width"] as num?)?.toDouble(),
          imageQuality: (args?["quality"] as num?)?.toInt(),
          requestFullMetadata: false,
        );
        return file?.path;
      default:
        throw Exception("Unknown ImageCapture method: $name");
    }
  }

  @override
  void dispose() {
    control.removeInvokeMethodListener(_invokeMethod);
    super.dispose();
  }
}
