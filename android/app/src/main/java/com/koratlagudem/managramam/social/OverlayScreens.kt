package com.koratlagudem.managramam.social

import android.net.Uri
import android.widget.ImageView
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.PickVisualMediaRequest
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.ArrowBack
import androidx.compose.material.icons.filled.AddCircle
import androidx.compose.material.icons.filled.Call
import androidx.compose.material.icons.filled.Check
import androidx.compose.material.icons.filled.Close
import androidx.compose.material.icons.filled.Info
import androidx.compose.material.icons.filled.LocationOn
import androidx.compose.material.icons.filled.Person
import androidx.compose.material.icons.filled.Share
import androidx.compose.material.icons.filled.Search
import androidx.compose.material.icons.filled.Send
import androidx.compose.material3.AssistChip
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.Card
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.FilterChip
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.ListItem
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.ModalBottomSheet
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.RadioButton
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.TopAppBar
import androidx.compose.material3.TopAppBarDefaults
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.compose.ui.viewinterop.AndroidView
import androidx.compose.ui.window.Dialog
import androidx.compose.ui.window.DialogProperties
import coil.compose.AsyncImage

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun SimpleTopBar(title: String, onBack: () -> Unit, action: (@Composable () -> Unit)? = null) {
    TopAppBar(
        title = { Text(title, fontWeight = FontWeight.Bold, maxLines = 1, overflow = TextOverflow.Ellipsis) },
        navigationIcon = { IconButton(onClick = onBack) { Icon(Icons.Default.ArrowBack, "Back") } },
        actions = { action?.invoke() },
        colors = TopAppBarDefaults.topAppBarColors(containerColor = MaterialTheme.colorScheme.surface)
    )
}

@Composable
fun NotificationsScreen(
    notifications: List<VillageNotification>,
    onBack: () -> Unit,
    onMarkRead: () -> Unit
) {
    Column(Modifier.fillMaxSize().background(MaterialTheme.colorScheme.background)) {
        SimpleTopBar("Notifications", onBack) {
            TextButton(onClick = onMarkRead) { Text("Mark all read") }
        }
        LazyColumn {
            item {
                Text("Today", fontWeight = FontWeight.Bold, fontSize = 18.sp, modifier = Modifier.padding(16.dp))
            }
            items(notifications, key = { it.id }) { notification ->
                Row(
                    Modifier.fillMaxWidth()
                        .background(if (!notification.read) SocialPurple.copy(alpha = .055f) else Color.Transparent)
                        .padding(horizontal = 16.dp, vertical = 12.dp),
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    if (notification.person != null) PersonAvatar(notification.person, size = 47)
                    else Box(Modifier.size(47.dp).background(SocialPurple.copy(alpha = .12f), CircleShape), contentAlignment = Alignment.Center) {
                        Icon(Icons.Default.Info, null, tint = SocialPurple)
                    }
                    Column(Modifier.padding(start = 12.dp).weight(1f)) {
                        Text(notification.message, lineHeight = 19.sp)
                        Text(notification.time, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant, modifier = Modifier.padding(top = 3.dp))
                    }
                    if (notification.important) {
                        Surface(color = MaterialTheme.colorScheme.errorContainer, shape = RoundedCornerShape(14.dp)) {
                            Text("Alert", color = MaterialTheme.colorScheme.onErrorContainer, fontWeight = FontWeight.Bold, modifier = Modifier.padding(horizontal = 10.dp, vertical = 6.dp))
                        }
                    } else if (!notification.read) {
                        Box(Modifier.size(8.dp).background(SocialPurple, CircleShape))
                    }
                }
                HorizontalDivider(Modifier.padding(start = 75.dp), color = MaterialTheme.colorScheme.outlineVariant.copy(alpha = .5f))
            }
            item {
                Text(
                    "You’re all caught up with village activity.",
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                    textAlign = TextAlign.Center,
                    modifier = Modifier.fillMaxWidth().padding(28.dp)
                )
            }
        }
    }
}

@Composable
fun MessagesScreen(
    conversations: List<Conversation>,
    onBack: () -> Unit,
    onConversation: (Conversation) -> Unit
) {
    var query by rememberSaveable { mutableStateOf("") }
    val filtered = conversations.filter { it.person.name.contains(query, true) || it.preview.contains(query, true) }
    Column(Modifier.fillMaxSize().background(MaterialTheme.colorScheme.background)) {
        SimpleTopBar("Village messages", onBack)
        OutlinedTextField(
            value = query, onValueChange = { query = it },
            modifier = Modifier.fillMaxWidth().padding(horizontal = 14.dp, vertical = 8.dp),
            placeholder = { Text("Search conversations") },
            leadingIcon = { Icon(Icons.Default.Search, null) },
            singleLine = true,
            shape = RoundedCornerShape(18.dp)
        )
        Text("Messages", fontWeight = FontWeight.Bold, modifier = Modifier.padding(horizontal = 18.dp, vertical = 8.dp))
        LazyColumn {
            items(filtered, key = { it.id }) { conversation ->
                Row(
                    Modifier.fillMaxWidth().clickable { onConversation(conversation) }.padding(horizontal = 16.dp, vertical = 10.dp),
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    PersonAvatar(conversation.person, size = 56, online = conversation.online)
                    Column(Modifier.padding(start = 12.dp).weight(1f)) {
                        VerifiedName(conversation.person)
                        Text(
                            "${conversation.preview} · ${conversation.time}",
                            maxLines = 1,
                            overflow = TextOverflow.Ellipsis,
                            color = if (conversation.unread > 0) MaterialTheme.colorScheme.onSurface else MaterialTheme.colorScheme.onSurfaceVariant,
                            fontWeight = if (conversation.unread > 0) FontWeight.SemiBold else FontWeight.Normal
                        )
                    }
                    if (conversation.unread > 0) {
                        Box(Modifier.size(23.dp).background(SocialPurple, CircleShape), contentAlignment = Alignment.Center) {
                            Text(conversation.unread.toString(), color = Color.White, fontSize = 11.sp, fontWeight = FontWeight.Bold)
                        }
                    } else Icon(Icons.Default.AddCircle, "Send photo", tint = MaterialTheme.colorScheme.onSurfaceVariant)
                }
            }
        }
    }
}

@Composable
fun ChatScreen(conversation: Conversation, messages: List<ChatMessage>, onBack: () -> Unit, onSend: (String) -> Unit) {
    var draft by rememberSaveable(conversation.id) { mutableStateOf("") }
    Scaffold(
        topBar = {
            SimpleTopBar(conversation.person.name, onBack)
        },
        bottomBar = {
            Row(
                Modifier.fillMaxWidth().background(MaterialTheme.colorScheme.surface).navigationBarsPadding().imePadding().padding(10.dp),
                verticalAlignment = Alignment.CenterVertically
            ) {
                Box(Modifier.size(42.dp).background(SocialPurple, CircleShape), contentAlignment = Alignment.Center) {
                    Icon(Icons.Default.AddCircle, "Camera", tint = Color.White)
                }
                OutlinedTextField(
                    value = draft,
                    onValueChange = { draft = it },
                    modifier = Modifier.padding(start = 8.dp).weight(1f),
                    placeholder = { Text("Message…") },
                    singleLine = true,
                    shape = RoundedCornerShape(24.dp),
                    trailingIcon = {
                        IconButton(onClick = {
                            if (draft.isNotBlank()) {
                                onSend(draft)
                                draft = ""
                            }
                        }) { Icon(Icons.Default.Send, "Send", tint = SocialPurple) }
                    }
                )
            }
        }
    ) { padding ->
        LazyColumn(
            Modifier.fillMaxSize().padding(padding),
            contentPadding = PaddingValues(14.dp),
            verticalArrangement = Arrangement.spacedBy(8.dp)
        ) {
            item {
                Column(Modifier.fillMaxWidth().padding(18.dp), horizontalAlignment = Alignment.CenterHorizontally) {
                    PersonAvatar(conversation.person, size = 76)
                    VerifiedName(conversation.person, Modifier.padding(top = 8.dp))
                    Text(conversation.person.location, color = MaterialTheme.colorScheme.onSurfaceVariant)
                }
            }
            items(messages, key = { it.id }) { message ->
                Row(Modifier.fillMaxWidth(), horizontalArrangement = if (message.mine) Arrangement.End else Arrangement.Start) {
                    Surface(
                        shape = RoundedCornerShape(18.dp),
                        color = if (message.mine) SocialPurple else MaterialTheme.colorScheme.surfaceVariant,
                        modifier = Modifier.fillMaxWidth(.76f)
                    ) {
                        Column(Modifier.padding(horizontal = 14.dp, vertical = 9.dp)) {
                            Text(message.text, color = if (message.mine) Color.White else MaterialTheme.colorScheme.onSurfaceVariant)
                            Text(message.time, fontSize = 10.sp, color = if (message.mine) Color.White.copy(alpha = .7f) else MaterialTheme.colorScheme.onSurfaceVariant, modifier = Modifier.align(Alignment.End))
                        }
                    }
                }
            }
        }
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun CommentsSheet(post: SocialPost, currentUser: Person, comments: List<SocialComment>, onDismiss: () -> Unit, onAdd: (String) -> Unit) {
    var draft by rememberSaveable(post.id) { mutableStateOf("") }
    ModalBottomSheet(onDismissRequest = onDismiss) {
        Column(Modifier.fillMaxHeight(.78f).imePadding()) {
            Text("Comments", fontWeight = FontWeight.Black, fontSize = 18.sp, modifier = Modifier.align(Alignment.CenterHorizontally).padding(bottom = 12.dp))
            HorizontalDivider()
            LazyColumn(Modifier.weight(1f), contentPadding = PaddingValues(vertical = 8.dp)) {
                items(comments, key = { it.id }) { comment ->
                    Row(Modifier.fillMaxWidth().padding(horizontal = 16.dp, vertical = 9.dp), verticalAlignment = Alignment.Top) {
                        PersonAvatar(comment.person, size = 38)
                        Column(Modifier.padding(start = 10.dp).weight(1f)) {
                            Row(verticalAlignment = Alignment.CenterVertically) {
                                Text(comment.person.handle, fontWeight = FontWeight.Bold, style = MaterialTheme.typography.labelMedium)
                                Text("  ${comment.time}", color = MaterialTheme.colorScheme.onSurfaceVariant, style = MaterialTheme.typography.labelSmall)
                            }
                            Text(comment.text, modifier = Modifier.padding(top = 3.dp), lineHeight = 19.sp)
                        }
                        Text("♡", fontSize = 18.sp)
                    }
                }
            }
            Row(Modifier.fillMaxWidth().padding(10.dp), verticalAlignment = Alignment.CenterVertically) {
                PersonAvatar(currentUser, size = 38)
                OutlinedTextField(
                    draft, { draft = it },
                    modifier = Modifier.padding(start = 8.dp).weight(1f),
                    placeholder = { Text("Add a comment…") },
                    singleLine = true,
                    shape = RoundedCornerShape(22.dp),
                    trailingIcon = {
                        TextButton(onClick = { if (draft.isNotBlank()) { onAdd(draft); draft = "" } }) { Text("Post", fontWeight = FontWeight.Bold) }
                    }
                )
            }
        }
    }
}

@Composable
fun StoryViewer(story: Story, onClose: () -> Unit) {
    Dialog(onDismissRequest = onClose, properties = DialogProperties(usePlatformDefaultWidth = false, decorFitsSystemWindows = false)) {
        Box(
            Modifier.fillMaxSize().background(Brush.verticalGradient(story.person.colors.map(::Color))).statusBarsPadding()
                .clickable { onClose() }
        ) {
            if (story.mediaUrl != null) {
                AsyncImage(model = story.mediaUrl, contentDescription = story.subtitle, contentScale = ContentScale.Crop, modifier = Modifier.fillMaxSize())
                Box(Modifier.fillMaxSize().background(Brush.verticalGradient(listOf(Color.Black.copy(alpha = .25f), Color.Transparent, Color.Black.copy(alpha = .45f)))))
            }
            Box(Modifier.fillMaxWidth().padding(horizontal = 10.dp, vertical = 8.dp).height(3.dp).background(Color.White.copy(alpha = .75f), RoundedCornerShape(3.dp)))
            Row(Modifier.fillMaxWidth().padding(14.dp), verticalAlignment = Alignment.CenterVertically) {
                PersonAvatar(story.person, size = 42)
                Column(Modifier.padding(start = 10.dp).weight(1f)) {
                    Text(story.person.handle, color = Color.White, fontWeight = FontWeight.Bold)
                    Text("Just now", color = Color.White.copy(alpha = .75f), fontSize = 11.sp)
                }
                IconButton(onClick = onClose) { Icon(Icons.Default.Close, "Close story", tint = Color.White) }
            }
            Column(Modifier.align(Alignment.Center).padding(30.dp), horizontalAlignment = Alignment.CenterHorizontally) {
                Text(if (story.mine) "📷" else story.person.initials, fontSize = 94.sp, fontWeight = FontWeight.Black, color = Color.White.copy(alpha = .9f))
                Text(story.title, color = Color.White, fontSize = 30.sp, fontWeight = FontWeight.Black, textAlign = TextAlign.Center)
                Text(story.subtitle, color = Color.White.copy(alpha = .88f), fontSize = 17.sp, textAlign = TextAlign.Center, modifier = Modifier.padding(top = 8.dp))
            }
        }
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun CreatePostScreen(
    onClose: () -> Unit,
    user: Person,
    busy: Boolean,
    onPublish: (String, PostKind, String, String, Uri?) -> Unit
) {
    var caption by rememberSaveable { mutableStateOf("") }
    var location by rememberSaveable { mutableStateOf("Koratlagudem") }
    var selectedKind by rememberSaveable { mutableStateOf(PostKind.COMMUNITY) }
    var audience by rememberSaveable { mutableStateOf("Village") }
    var photoUri by remember { mutableStateOf<Uri?>(null) }
    var paletteIndex by rememberSaveable { mutableStateOf(0) }
    val palettes = listOf(
        listOf(0xFF6D28D9, 0xFFEC4899, 0xFFF59E0B),
        listOf(0xFF0F766E, 0xFF22C55E, 0xFF67E8F9),
        listOf(0xFF0369A1, 0xFF6366F1, 0xFFC4B5FD),
        listOf(0xFFB45309, 0xFFF59E0B, 0xFFFDE68A)
    )
    val picker = rememberLauncherForActivityResult(ActivityResultContracts.PickVisualMedia()) { uri -> photoUri = uri }
    Scaffold(
        topBar = {
            TopAppBar(
                title = { Text("Create new post", fontWeight = FontWeight.Bold) },
                navigationIcon = { IconButton(onClick = onClose) { Icon(Icons.Default.Close, "Close") } },
                actions = {
                    TextButton(
                        enabled = caption.isNotBlank() && !busy,
                        onClick = { onPublish(caption, selectedKind, location, audience, photoUri) }
                    ) { Text("Share", fontWeight = FontWeight.Black) }
                }
            )
        }
    ) { padding ->
        LazyColumn(
            Modifier.fillMaxSize().padding(padding).imePadding(),
            contentPadding = PaddingValues(bottom = 30.dp)
        ) {
            item {
                Row(Modifier.padding(16.dp), verticalAlignment = Alignment.Top) {
                    PersonAvatar(user, size = 48)
                    OutlinedTextField(
                        caption, { if (it.length <= 500) caption = it },
                        modifier = Modifier.padding(start = 10.dp).weight(1f),
                        placeholder = { Text("Share what’s happening in Koratlagudem…") },
                        minLines = 5,
                        supportingText = { Text("${caption.length}/500", modifier = Modifier.fillMaxWidth(), textAlign = TextAlign.End) },
                        shape = RoundedCornerShape(16.dp)
                    )
                }
            }
            item {
                if (photoUri != null) {
                    Box(Modifier.fillMaxWidth().height(270.dp).padding(horizontal = 16.dp).clip(RoundedCornerShape(18.dp))) {
                        AndroidView(
                            factory = { context -> ImageView(context).apply { scaleType = ImageView.ScaleType.CENTER_CROP } },
                            update = { it.setImageURI(photoUri) },
                            modifier = Modifier.fillMaxSize()
                        )
                        IconButton(onClick = { photoUri = null }, modifier = Modifier.align(Alignment.TopEnd).padding(6.dp).background(Color.Black.copy(alpha = .5f), CircleShape)) {
                            Icon(Icons.Default.Close, "Remove photo", tint = Color.White)
                        }
                    }
                } else {
                    Card(
                        modifier = Modifier.fillMaxWidth().height(210.dp).padding(horizontal = 16.dp).clickable {
                            picker.launch(PickVisualMediaRequest(ActivityResultContracts.PickVisualMedia.ImageAndVideo))
                        },
                        shape = RoundedCornerShape(18.dp)
                    ) {
                        Column(Modifier.fillMaxSize().background(Brush.linearGradient(palettes[paletteIndex].map(::Color))), horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.Center) {
                            Icon(Icons.Default.AddCircle, null, tint = Color.White, modifier = Modifier.size(44.dp))
                            Text("Add a photo or video", color = Color.White, fontWeight = FontWeight.Bold, modifier = Modifier.padding(top = 8.dp))
                            Text("Uses Android’s private media picker", color = Color.White.copy(alpha = .82f), style = MaterialTheme.typography.bodySmall)
                        }
                    }
                }
            }
            item {
                Text("Post type", fontWeight = FontWeight.Bold, modifier = Modifier.padding(start = 16.dp, top = 20.dp))
                androidx.compose.foundation.lazy.LazyRow(contentPadding = PaddingValues(horizontal = 14.dp, vertical = 8.dp), horizontalArrangement = Arrangement.spacedBy(7.dp)) {
                    items(PostKind.entries.size) { index ->
                        val kind = PostKind.entries[index]
                        FilterChip(selected = selectedKind == kind, onClick = { selectedKind = kind }, label = { Text("${kind.emoji} ${kind.label}") })
                    }
                }
            }
            item {
                Text("Post colour", fontWeight = FontWeight.Bold, modifier = Modifier.padding(start = 16.dp, top = 8.dp))
                Row(Modifier.padding(14.dp), horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                    palettes.forEachIndexed { index, colors ->
                        Box(
                            Modifier.size(44.dp).background(Brush.linearGradient(colors.map(::Color)), CircleShape)
                                .clickable { paletteIndex = index },
                            contentAlignment = Alignment.Center
                        ) { if (paletteIndex == index) Icon(Icons.Default.Check, "Selected", tint = Color.White) }
                    }
                }
            }
            item {
                HorizontalDivider()
                ListItem(
                    headlineContent = { Text("Location", fontWeight = FontWeight.SemiBold) },
                    supportingContent = { OutlinedTextField(location, { location = it }, singleLine = true, modifier = Modifier.fillMaxWidth()) },
                    leadingContent = { Icon(Icons.Default.LocationOn, null, tint = SocialPurple) }
                )
                ListItem(
                    headlineContent = { Text("Who can see this?", fontWeight = FontWeight.SemiBold) },
                    supportingContent = { Text("Choose Village for members or Public for shareable posts.") },
                    leadingContent = { Icon(if (audience == "Public") Icons.Default.Share else Icons.Default.Person, null, tint = SocialPurple) }
                )
                Row(Modifier.fillMaxWidth().padding(horizontal = 62.dp)) {
                    listOf("Village", "Public").forEach { option ->
                        Row(Modifier.weight(1f).clickable { audience = option }, verticalAlignment = Alignment.CenterVertically) {
                            RadioButton(selected = audience == option, onClick = { audience = option })
                            Text(option)
                        }
                    }
                }
            }
            item {
                Button(
                    enabled = caption.isNotBlank() && !busy,
                    onClick = { onPublish(caption, selectedKind, location, audience, photoUri) },
                    modifier = Modifier.fillMaxWidth().padding(16.dp).height(52.dp),
                    colors = ButtonDefaults.buttonColors(containerColor = SocialPurple)
                ) {
                    Icon(Icons.Default.Send, null); Spacer(Modifier.width(8.dp)); Text(if (busy) "Sharing…" else "Share with Koratlagudem", fontWeight = FontWeight.Bold)
                }
                Text(
                    "Be kind, verify alerts before posting, and never share private contact or household information without consent.",
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                    textAlign = TextAlign.Center,
                    modifier = Modifier.fillMaxWidth().padding(horizontal = 28.dp)
                )
            }
        }
    }
}
