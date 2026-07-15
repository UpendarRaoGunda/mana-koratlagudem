package com.koratlagudem.managramam.social

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.CheckCircle
import androidx.compose.material.icons.filled.Lock
import androidx.compose.material.icons.filled.Person
import androidx.compose.material3.Button
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.FilterChip
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp

@Composable
fun LiveLoadingScreen() {
    Box(
        Modifier.fillMaxSize().background(Brush.verticalGradient(listOf(Color(0xFF4C1D95), Color(0xFF7C3AED), Color(0xFF0F766E)))),
        contentAlignment = Alignment.Center
    ) {
        Column(horizontalAlignment = Alignment.CenterHorizontally) {
            Box(Modifier.size(86.dp).background(Color.White.copy(alpha = .16f), CircleShape), contentAlignment = Alignment.Center) {
                Text("MK", color = Color.White, fontWeight = FontWeight.Black, fontSize = 27.sp)
            }
            Text("మన కోరట్లగూడెం", color = Color.White, fontWeight = FontWeight.Black, fontSize = 25.sp, modifier = Modifier.padding(top = 18.dp))
            CircularProgressIndicator(color = Color.White, modifier = Modifier.padding(top = 20.dp).size(30.dp))
        }
    }
}

@Composable
fun AuthScreen(state: LiveSocialState) {
    var registering by rememberSaveable { mutableStateOf(false) }
    var email by rememberSaveable { mutableStateOf("") }
    var password by rememberSaveable { mutableStateOf("") }
    var name by rememberSaveable { mutableStateOf("") }
    var handle by rememberSaveable { mutableStateOf("") }
    val valid = email.contains("@") && password.length >= 8 && (!registering || (name.length >= 2 && handle.removePrefix("@").length >= 3))

    Box(
        Modifier.fillMaxSize().background(Brush.verticalGradient(listOf(Color(0xFF4C1D95), Color(0xFF6D28D9), MaterialTheme.colorScheme.background)))
            .statusBarsPadding().imePadding()
    ) {
        Column(
            Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(horizontal = 22.dp, vertical = 24.dp),
            horizontalAlignment = Alignment.CenterHorizontally
        ) {
            Box(Modifier.size(76.dp).background(Color.White.copy(alpha = .16f), CircleShape), contentAlignment = Alignment.Center) {
                Text("MK", color = Color.White, fontWeight = FontWeight.Black, fontSize = 25.sp)
            }
            Text("మన కోరట్లగూడెం", color = Color.White, fontSize = 27.sp, fontWeight = FontWeight.Black, modifier = Modifier.padding(top = 12.dp))
            Text("Our village. Our people. Our trusted space.", color = Color.White.copy(alpha = .84f), textAlign = TextAlign.Center)

            Surface(
                modifier = Modifier.fillMaxWidth().padding(top = 24.dp),
                shape = RoundedCornerShape(26.dp),
                color = MaterialTheme.colorScheme.surface,
                shadowElevation = 8.dp
            ) {
                Column(Modifier.padding(20.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
                    Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        FilterChip(selected = !registering, onClick = { registering = false; state.clearMessage() }, label = { Text("Sign in") }, modifier = Modifier.weight(1f))
                        FilterChip(selected = registering, onClick = { registering = true; state.clearMessage() }, label = { Text("Create account") }, modifier = Modifier.weight(1f))
                    }
                    Text(if (registering) "Join Mana Koratlagudem" else "Welcome back", fontWeight = FontWeight.Black, fontSize = 22.sp)
                    if (registering) {
                        OutlinedTextField(name, { name = it }, modifier = Modifier.fillMaxWidth(), label = { Text("Full name") }, leadingIcon = { Icon(Icons.Default.Person, null) }, singleLine = true)
                        OutlinedTextField(handle, { handle = it.lowercase().replace(" ", "_") }, modifier = Modifier.fillMaxWidth(), label = { Text("Village handle") }, prefix = { Text("@") }, supportingText = { Text("Letters, numbers and underscores") }, singleLine = true)
                    }
                    OutlinedTextField(
                        email, { email = it.trim() }, modifier = Modifier.fillMaxWidth(), label = { Text("Email") },
                        keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Email), singleLine = true
                    )
                    OutlinedTextField(
                        password, { password = it }, modifier = Modifier.fillMaxWidth(), label = { Text("Password") },
                        leadingIcon = { Icon(Icons.Default.Lock, null) }, visualTransformation = PasswordVisualTransformation(),
                        supportingText = { Text("At least 8 characters") }, singleLine = true
                    )
                    state.message?.let {
                        Text(it, color = MaterialTheme.colorScheme.error, style = MaterialTheme.typography.bodyMedium)
                    }
                    Button(
                        enabled = valid && !state.busy,
                        onClick = {
                            if (registering) state.register(email, password, name, handle) else state.login(email, password)
                        },
                        modifier = Modifier.fillMaxWidth().height(52.dp)
                    ) {
                        if (state.busy) CircularProgressIndicator(color = Color.White, strokeWidth = 2.dp, modifier = Modifier.size(20.dp))
                        else Text(if (registering) "Create secure account" else "Sign in", fontWeight = FontWeight.Bold)
                    }
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Icon(Icons.Default.CheckCircle, null, tint = SocialGreen, modifier = Modifier.size(18.dp))
                        Text(" Profiles and activity are saved securely to the live service.", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                    }
                }
            }
            Spacer(Modifier.height(20.dp))
            Text("By continuing, you agree to use the community respectfully and never publish private household information without consent.", color = MaterialTheme.colorScheme.onSurfaceVariant, style = MaterialTheme.typography.bodySmall, textAlign = TextAlign.Center)
        }
    }
}
