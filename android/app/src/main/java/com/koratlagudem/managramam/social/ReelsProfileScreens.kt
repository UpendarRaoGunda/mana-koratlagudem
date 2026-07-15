package com.koratlagudem.managramam.social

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
import androidx.compose.foundation.layout.RowScope
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.grid.GridCells
import androidx.compose.foundation.lazy.grid.LazyVerticalGrid
import androidx.compose.foundation.lazy.grid.items
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Add
import androidx.compose.material.icons.filled.AccountBox
import androidx.compose.material.icons.filled.Edit
import androidx.compose.material.icons.filled.Favorite
import androidx.compose.material.icons.filled.List
import androidx.compose.material.icons.filled.MailOutline
import androidx.compose.material.icons.filled.MoreVert
import androidx.compose.material.icons.filled.Notifications
import androidx.compose.material.icons.filled.PlayArrow
import androidx.compose.material.icons.filled.Refresh
import androidx.compose.material.icons.filled.Send
import androidx.compose.material.icons.filled.Settings
import androidx.compose.material.icons.filled.Star
import androidx.compose.material.icons.outlined.FavoriteBorder
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.FilledTonalButton
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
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
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp

@Composable
fun ReelsScreen(
    state: LiveSocialState,
    contentPadding: PaddingValues,
    onComments: (SocialPost) -> Unit,
    onProfile: (Person) -> Unit
) {
    val context = androidx.compose.ui.platform.LocalContext.current
    val reels = state.explorePosts.filter { it.video }
    LazyColumn(
        modifier = Modifier.fillMaxSize().background(Color.Black),
        contentPadding = PaddingValues(bottom = contentPadding.calculateBottomPadding()),
        verticalArrangement = Arrangement.spacedBy(2.dp)
    ) {
        items(reels, key = { "reel-${it.id}" }) { post ->
            var playing by rememberSaveable(post.id) { mutableStateOf(true) }
            Box(
                Modifier.fillMaxWidth().height(660.dp)
                    .background(Brush.verticalGradient(post.colors.map(::Color)))
                    .clickable { playing = !playing }
            ) {
                Box(
                    Modifier.fillMaxSize().background(
                        Brush.verticalGradient(listOf(Color.Transparent, Color.Transparent, Color.Black.copy(alpha = .72f)))
                    )
                )
                Text(post.kind.emoji, fontSize = 104.sp, modifier = Modifier.align(Alignment.Center).padding(bottom = 70.dp))
                if (!playing) {
                    Box(Modifier.align(Alignment.Center).size(78.dp).background(Color.Black.copy(alpha = .4f), CircleShape), contentAlignment = Alignment.Center) {
                        Icon(Icons.Default.PlayArrow, "Play", tint = Color.White, modifier = Modifier.size(50.dp))
                    }
                }
                Row(
                    Modifier.align(Alignment.TopStart).fillMaxWidth().padding(18.dp),
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    Text("Village Reels", color = Color.White, fontWeight = FontWeight.Black, fontSize = 22.sp)
                    Spacer(Modifier.weight(1f))
                }
                Column(
                    Modifier.align(Alignment.CenterEnd).padding(end = 10.dp, bottom = 74.dp),
                    horizontalAlignment = Alignment.CenterHorizontally,
                    verticalArrangement = Arrangement.spacedBy(8.dp)
                ) {
                    ReelAction(if (post.liked) Icons.Default.Favorite else Icons.Outlined.FavoriteBorder, post.likes.toString(), if (post.liked) SocialRed else Color.White) { state.toggleLike(post.id) }
                    ReelAction(Icons.Default.MailOutline, post.comments.toString(), Color.White) { onComments(post) }
                    ReelAction(Icons.Default.Send, "Share", Color.White) { sharePost(context, post) }
                    ReelAction(Icons.Default.Star, "Save", if (post.saved) SocialGold else Color.White) { state.toggleSaved(post.id) }
                }
                Column(Modifier.align(Alignment.BottomStart).fillMaxWidth(.82f).padding(16.dp)) {
                    Row(verticalAlignment = Alignment.CenterVertically, modifier = Modifier.clickable { onProfile(post.author) }) {
                        PersonAvatar(post.author, size = 39)
                        Text(post.author.handle, color = Color.White, fontWeight = FontWeight.Bold, modifier = Modifier.padding(start = 9.dp))
                        if (!post.following) {
                            OutlinedButton(
                                onClick = { state.toggleFollow(post.author) },
                                modifier = Modifier.padding(start = 10.dp).height(32.dp),
                                contentPadding = PaddingValues(horizontal = 12.dp, vertical = 0.dp),
                                colors = ButtonDefaults.outlinedButtonColors(contentColor = Color.White)
                            ) { Text("Follow", fontSize = 12.sp) }
                        }
                    }
                    Text(post.caption, color = Color.White, maxLines = 3, overflow = TextOverflow.Ellipsis, lineHeight = 19.sp, modifier = Modifier.padding(top = 10.dp))
                    Row(verticalAlignment = Alignment.CenterVertically, modifier = Modifier.padding(top = 8.dp)) {
                        Icon(Icons.Default.PlayArrow, null, tint = Color.White, modifier = Modifier.size(16.dp))
                        Text(" Original village audio · ${post.location}", color = Color.White.copy(alpha = .9f), fontSize = 12.sp, maxLines = 1)
                    }
                }
            }
        }
        if (reels.isEmpty()) {
            item {
                Column(Modifier.fillParentMaxSize().padding(40.dp), horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.Center) {
                    Text("🎬", fontSize = 58.sp)
                    Text("No village reels yet", color = Color.White, fontWeight = FontWeight.Black, fontSize = 20.sp, modifier = Modifier.padding(top = 12.dp))
                    Text("Video posts shared by members will appear here.", color = Color.White.copy(alpha = .75f), textAlign = androidx.compose.ui.text.style.TextAlign.Center)
                }
            }
        }
    }
}

@Composable
private fun ReelAction(icon: androidx.compose.ui.graphics.vector.ImageVector, label: String, tint: Color, onClick: () -> Unit) {
    Column(horizontalAlignment = Alignment.CenterHorizontally) {
        IconButton(onClick = onClick) { Icon(icon, label, tint = tint, modifier = Modifier.size(29.dp)) }
        Text(label, color = Color.White, fontWeight = FontWeight.SemiBold, fontSize = 11.sp)
    }
}

@Composable
fun ProfileScreen(
    state: LiveSocialState,
    contentPadding: PaddingValues,
    darkMode: Boolean,
    onDarkMode: () -> Unit,
    onCreate: () -> Unit
) {
    val user = state.currentUser ?: return
    var tab by rememberSaveable { mutableStateOf("Posts") }
    var showEdit by rememberSaveable { mutableStateOf(false) }
    val avatarPicker = rememberLauncherForActivityResult(ActivityResultContracts.PickVisualMedia()) { uri -> uri?.let(state::uploadAvatar) }
    val gridPosts = when (tab) {
        "Saved" -> state.savedPosts
        else -> state.profilePosts
    }
    Column(Modifier.fillMaxSize().background(MaterialTheme.colorScheme.background).padding(bottom = contentPadding.calculateBottomPadding())) {
        Row(Modifier.fillMaxWidth().padding(14.dp), verticalAlignment = Alignment.CenterVertically) {
            Text(user.handle, fontWeight = FontWeight.Black, fontSize = 21.sp, modifier = Modifier.weight(1f))
            IconButton(onClick = onDarkMode) { Icon(if (darkMode) Icons.Default.Refresh else Icons.Default.Settings, "Toggle theme") }
            TextButton(onClick = state::logout) { Text("Sign out") }
        }
        Row(Modifier.fillMaxWidth().padding(horizontal = 18.dp), verticalAlignment = Alignment.CenterVertically) {
            PersonAvatar(user, modifier = Modifier.clickable { avatarPicker.launch(PickVisualMediaRequest(ActivityResultContracts.PickVisualMedia.ImageOnly)) }, size = 86, ring = true)
            Spacer(Modifier.width(20.dp))
            ProfileStat(state.profilePosts.size.toString(), "Posts")
            ProfileStat(user.followersCount.toString(), "Followers")
            ProfileStat(user.followingCount.toString(), "Following")
        }
        Column(Modifier.padding(horizontal = 18.dp, vertical = 12.dp)) {
            VerifiedName(user)
            Text(user.location, fontWeight = FontWeight.Medium)
            Text(user.bio.ifBlank { "Add a bio so village members know you." }, color = MaterialTheme.colorScheme.onSurfaceVariant, style = MaterialTheme.typography.bodyMedium)
            Text("#ManaKoratlagudem", color = SocialPurple, fontWeight = FontWeight.SemiBold, modifier = Modifier.padding(top = 2.dp))
        }
        Row(Modifier.fillMaxWidth().padding(horizontal = 14.dp), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            FilledTonalButton(onClick = { showEdit = true }, modifier = Modifier.weight(1f)) {
                Icon(Icons.Default.Edit, null, modifier = Modifier.size(17.dp)); Spacer(Modifier.width(6.dp)); Text("Edit profile")
            }
            FilledTonalButton(onClick = onCreate, modifier = Modifier.weight(1f)) {
                Icon(Icons.Default.Add, null, modifier = Modifier.size(18.dp)); Spacer(Modifier.width(6.dp)); Text("New post")
            }
        }
        Row(Modifier.fillMaxWidth().padding(top = 8.dp)) {
            ProfileTab(Icons.Default.List, "Posts", tab == "Posts") { tab = "Posts" }
            ProfileTab(Icons.Default.Star, "Saved", tab == "Saved") { tab = "Saved" }
        }
        HorizontalDivider()
        if (gridPosts.isEmpty()) {
            Column(Modifier.fillMaxSize(), horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.Center) {
                Text("No posts here yet", fontWeight = FontWeight.Bold)
                Text("Saved posts and your new posts will appear here.", color = MaterialTheme.colorScheme.onSurfaceVariant)
            }
        } else {
            LazyVerticalGrid(columns = GridCells.Fixed(3), horizontalArrangement = Arrangement.spacedBy(2.dp), verticalArrangement = Arrangement.spacedBy(2.dp)) {
                items(gridPosts, key = { "profile-${tab}-${it.id}" }) { post ->
                    VillageMedia(post, compact = true, modifier = Modifier.clip(RoundedCornerShape(2.dp)))
                }
            }
        }
    }
    if (showEdit) EditProfileDialog(
        user = user,
        busy = state.busy,
        onDismiss = { showEdit = false },
        onSave = { name, bio, location -> state.updateProfile(name, bio, location) { if (it) showEdit = false } }
    )
}

@Composable
private fun RowScope.ProfileStat(number: String, label: String) {
    Column(horizontalAlignment = Alignment.CenterHorizontally, modifier = Modifier.weight(1f)) {
        Text(number, fontWeight = FontWeight.Black, fontSize = 18.sp)
        Text(label, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
    }
}

@Composable
private fun RowScope.ProfileTab(icon: androidx.compose.ui.graphics.vector.ImageVector, label: String, selected: Boolean, onClick: () -> Unit) {
    Column(
        Modifier.weight(1f).clickable(onClick = onClick).padding(10.dp),
        horizontalAlignment = Alignment.CenterHorizontally
    ) {
        Icon(icon, label, tint = if (selected) SocialPurple else MaterialTheme.colorScheme.onSurfaceVariant)
        if (selected) Box(Modifier.padding(top = 6.dp).width(30.dp).height(2.dp).background(SocialPurple, RoundedCornerShape(2.dp)))
    }
}

@Composable
private fun EditProfileDialog(user: Person, busy: Boolean, onDismiss: () -> Unit, onSave: (String, String, String) -> Unit) {
    var name by rememberSaveable(user.id) { mutableStateOf(user.name) }
    var bio by rememberSaveable(user.id) { mutableStateOf(user.bio) }
    var location by rememberSaveable(user.id) { mutableStateOf(user.location) }
    AlertDialog(
        onDismissRequest = onDismiss,
        title = { Text("Edit profile") },
        text = {
            Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {
                OutlinedTextField(name, { name = it }, label = { Text("Name") }, singleLine = true)
                OutlinedTextField(bio, { bio = it }, label = { Text("Bio") }, minLines = 2)
                OutlinedTextField(location, { location = it }, label = { Text("Village location") }, singleLine = true)
                Text("Changes are saved to your live account.", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
            }
        },
        confirmButton = { Button(enabled = !busy && name.length >= 2, onClick = { onSave(name, bio, location) }) { if (busy) Text("Saving…") else Text("Save") } },
        dismissButton = { TextButton(enabled = !busy, onClick = onDismiss) { Text("Cancel") } }
    )
}

@Composable
fun PublicProfileScreen(person: Person, posts: List<SocialPost>, onBack: () -> Unit, onMessage: () -> Unit, onFollow: () -> Unit) {
    Column(Modifier.fillMaxSize().background(MaterialTheme.colorScheme.background)) {
        SimpleTopBar(person.handle, onBack)
        Column(Modifier.padding(20.dp), horizontalAlignment = Alignment.CenterHorizontally) {
            PersonAvatar(person, size = 96, ring = true)
            VerifiedName(person, Modifier.padding(top = 10.dp))
            Text("Koratlagudem community member", color = MaterialTheme.colorScheme.onSurfaceVariant)
            Row(Modifier.fillMaxWidth().padding(vertical = 18.dp), horizontalArrangement = Arrangement.SpaceEvenly) {
                ProfileStat(posts.size.toString(), "Posts")
                ProfileStat(person.followersCount.toString(), "Followers")
                ProfileStat(person.followingCount.toString(), "Following")
            }
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                Button(onClick = onFollow, modifier = Modifier.weight(1f)) { Text(if (person.isFollowing) "Following" else "Follow") }
                OutlinedButton(onClick = onMessage, modifier = Modifier.weight(1f)) { Text("Message") }
            }
        }
        HorizontalDivider()
        LazyVerticalGrid(columns = GridCells.Fixed(3), horizontalArrangement = Arrangement.spacedBy(2.dp), verticalArrangement = Arrangement.spacedBy(2.dp)) {
            items(posts, key = { "public-${person.id}-${it.id}" }) { VillageMedia(it, compact = true) }
        }
    }
}
