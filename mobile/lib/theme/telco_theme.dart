import 'package:material_ui/material_ui.dart';

const blue = Color(0xff1f4e9d);
const navy = Color(0xff102b50);
const secondaryBlue = Color(0xff3478c9);
const red = Color(0xffd92d20);
const darkRed = Color(0xffb42318);
const silver = Color(0xffc0c7d1);
const background = Color(0xffeef2f6);
const ink = Color(0xff172b4d);

final telcoTheme = ThemeData(
  useMaterial3: true,
  brightness: Brightness.light,
  colorScheme: const ColorScheme.light(
    primary: blue,
    secondary: secondaryBlue,
    error: darkRed,
    surface: Colors.white,
    onSurface: ink,
    outline: silver,
  ),
  scaffoldBackgroundColor: background,
  navigationBarTheme: const NavigationBarThemeData(
    backgroundColor: Colors.white,
    indicatorColor: Color(0xffdce8fa),
    elevation: 2,
    height: 66,
  ),
  appBarTheme: const AppBarTheme(
    backgroundColor: navy,
    foregroundColor: Colors.white,
  ),
  inputDecorationTheme: InputDecorationTheme(
    filled: true,
    fillColor: Colors.white,
    border: OutlineInputBorder(borderRadius: BorderRadius.circular(12)),
  ),
);
