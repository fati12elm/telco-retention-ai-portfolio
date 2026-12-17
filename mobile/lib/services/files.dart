import 'dart:io';
import 'dart:typed_data';

import 'package:file_picker/file_picker.dart';
import 'package:flutter/services.dart';

import 'api.dart';

Future<(String, Uint8List)?> pickCsv() async {
  final picked = await FilePicker.platform.pickFiles(
    type: FileType.custom,
    allowedExtensions: ['csv'],
  );
  if (picked == null || picked.files.isEmpty) return null;
  final selected = picked.files.single;
  try {
    final path = selected.path;
    if (path == null) {
      throw const ApiFailure(422, 'Ce fichier ne peut pas être lu.');
    }
    final source = File(path);
    const maxSize = 8 * 1024 * 1024;
    if (selected.size > maxSize || await source.length() > maxSize) {
      throw const ApiFailure(413, 'Fichier trop volumineux (8 Mio maximum).');
    }
    final bytes = BytesBuilder();
    await for (final block in source.openRead(0, maxSize + 1)) {
      bytes.add(block);
    }
    if (bytes.length > maxSize) {
      throw const ApiFailure(413, 'Fichier trop volumineux (8 Mio maximum).');
    }
    return (selected.name, bytes.takeBytes());
  } finally {
    try {
      await FilePicker.platform.clearTemporaryFiles();
    } on PlatformException {
      // A file provider may manage its own cache.
    }
  }
}
