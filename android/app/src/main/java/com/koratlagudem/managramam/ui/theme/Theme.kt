package com.koratlagudem.managramam.ui.theme

import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Color

val VillagePurple = Color(0xFF6D28D9)
val VillagePurpleDark = Color(0xFF4C1D95)
val VillageTeal = Color(0xFF0F766E)
val VillageTealBright = Color(0xFF14B8A6)
val VillageAmber = Color(0xFFF59E0B)
val VillageRose = Color(0xFFE85D75)
val VillageSky = Color(0xFF0284C7)
val VillageGreen = Color(0xFF15803D)
val SoftLavender = Color(0xFFF4F0FF)
val Ink = Color(0xFF1D1630)

private val LightColors = lightColorScheme(
    primary = VillagePurple,
    onPrimary = Color.White,
    primaryContainer = Color(0xFFEDE4FF),
    onPrimaryContainer = Color(0xFF251047),
    secondary = VillageTeal,
    onSecondary = Color.White,
    secondaryContainer = Color(0xFFD1FAF5),
    onSecondaryContainer = Color(0xFF053D38),
    tertiary = VillageAmber,
    onTertiary = Color(0xFF422B00),
    tertiaryContainer = Color(0xFFFFE8B0),
    onTertiaryContainer = Color(0xFF3A2600),
    error = Color(0xFFB3261E),
    background = Color(0xFFFBF9FE),
    onBackground = Ink,
    surface = Color(0xFFFFFBFF),
    onSurface = Ink,
    surfaceVariant = Color(0xFFE9E3EE),
    onSurfaceVariant = Color(0xFF4B4552),
    outline = Color(0xFF7C7482),
    outlineVariant = Color(0xFFCEC6D2)
)

private val DarkColors = darkColorScheme(
    primary = Color(0xFFD0BCFF),
    onPrimary = Color(0xFF381E72),
    primaryContainer = VillagePurpleDark,
    onPrimaryContainer = Color(0xFFEADDFF),
    secondary = Color(0xFF7DE3D7),
    onSecondary = Color(0xFF003733),
    secondaryContainer = Color(0xFF075E57),
    onSecondaryContainer = Color(0xFFA7F3EA),
    tertiary = Color(0xFFFFC85C),
    onTertiary = Color(0xFF432C00),
    tertiaryContainer = Color(0xFF5F4100),
    onTertiaryContainer = Color(0xFFFFDEA0),
    background = Color(0xFF15121A),
    onBackground = Color(0xFFEAE1EE),
    surface = Color(0xFF15121A),
    onSurface = Color(0xFFEAE1EE),
    surfaceVariant = Color(0xFF4A454D),
    onSurfaceVariant = Color(0xFFCDC4D0),
    outline = Color(0xFF978E99),
    outlineVariant = Color(0xFF4A454D)
)

@Composable
fun KoratlagudemTheme(
    darkTheme: Boolean = isSystemInDarkTheme(),
    content: @Composable () -> Unit
) {
    MaterialTheme(
        colorScheme = if (darkTheme) DarkColors else LightColors,
        typography = MaterialTheme.typography,
        content = content
    )
}
