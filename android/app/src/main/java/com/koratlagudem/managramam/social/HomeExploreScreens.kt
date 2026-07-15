package com.koratlagudem.managramam.social

import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.foundation.lazy.grid.GridCells
import androidx.compose.foundation.lazy.grid.GridItemSpan
import androidx.compose.foundation.lazy.grid.LazyVerticalGrid
import androidx.compose.foundation.lazy.grid.items
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Build
import androidx.compose.material.icons.filled.DateRange
import androidx.compose.material.icons.filled.KeyboardArrowRight
import androidx.compose.material.icons.filled.MailOutline
import androidx.compose.material.icons.filled.Notifications
import androidx.compose.material.icons.filled.Search
import androidx.compose.material.icons.filled.ShoppingCart
import androidx.compose.material.icons.filled.Star
import androidx.compose.material3.AssistChip
import androidx.compose.material3.AssistChipDefaults
import androidx.compose.material3.Badge
import androidx.compose.material3.BadgedBox
import androidx.compose.material3.FilterChip
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.OutlinedTextFieldDefaults
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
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
import kotlinx.coroutines.delay

@Composable
fun HomeScreen(
    state: LiveSocialState,
    contentPadding: PaddingValues,
    onNotifications: () -> Unit,
    onMessages: () -> Unit,
    onStory: (Story) -> Unit,
    onComments: (SocialPost) -> Unit,
    onProfile: (Person) -> Unit,
    onQuickAction: (String) -> Unit
) {
    val unread = state.notifications.count { !it.read }
    val context = androidx.compose.ui.platform.LocalContext.current
    LazyColumn(
        modifier = Modifier.fillMaxSize().background(MaterialTheme.colorScheme.background),
        contentPadding = PaddingValues(bottom = contentPadding.calculateBottomPadding())
    ) {
        item {
            Row(
                Modifier.fillMaxWidth().padding(start = 16.dp, end = 8.dp, top = 10.dp, bottom = 8.dp),
                verticalAlignment = Alignment.CenterVertically
            ) {
                Column(Modifier.weight(1f)) {
                    Text("మన కోరట్లగూడెం", fontWeight = FontWeight.Black, fontSize = 22.sp, color = SocialPurple)
                    Text("MANA KORATLAGUDEM", style = MaterialTheme.typography.labelSmall, letterSpacing = 1.4.sp)
                }
                IconButton(onClick = onNotifications) {
                    BadgedBox(badge = { if (unread > 0) Badge { Text(unread.toString()) } }) {
                        Icon(Icons.Default.Notifications, "Notifications", modifier = Modifier.size(27.dp))
                    }
                }
                IconButton(onClick = onMessages) {
                    BadgedBox(badge = { Badge { Text("3") } }) {
                        Icon(Icons.Default.MailOutline, "Messages", modifier = Modifier.size(25.dp))
                    }
                }
            }
        }

        item { VillagePulseCard(state) }
        item {
            val liveStories = buildList {
                state.currentUser?.let { add(Story("my-story", it, "Your story", "Share a village moment", mine = true)) }
                addAll(state.stories.filterNot { it.person.id == state.currentUser?.id })
            }
            StoriesStrip(stories = liveStories, onStory = onStory)
            Box(Modifier.fillMaxWidth().height(1.dp).background(MaterialTheme.colorScheme.outlineVariant.copy(alpha = .55f)))
        }
        item {
            Column(Modifier.padding(vertical = 14.dp)) {
                Row(
                    Modifier.fillMaxWidth().padding(horizontal = 16.dp),
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    Text("Village shortcuts", fontWeight = FontWeight.Bold, style = MaterialTheme.typography.titleMedium)
                    Spacer(Modifier.weight(1f))
                    Text("See all", color = SocialPurple, style = MaterialTheme.typography.labelLarge, modifier = Modifier.clickable { onQuickAction("All") })
                }
                Row(
                    Modifier.fillMaxWidth().padding(top = 13.dp, start = 10.dp, end = 10.dp),
                    horizontalArrangement = Arrangement.SpaceAround
                ) {
                    RoundAction(Icons.Default.Notifications, "Alerts", Color(0xFFE11D48)) { onQuickAction("Alerts") }
                    RoundAction(Icons.Default.DateRange, "Events", Color(0xFF7C3AED)) { onQuickAction("Events") }
                    RoundAction(Icons.Default.ShoppingCart, "Market", Color(0xFFEA580C)) { onQuickAction("Market") }
                    RoundAction(Icons.Default.Build, "Services", Color(0xFF0284C7)) { onQuickAction("Services") }
                }
            }
            Box(Modifier.fillMaxWidth().height(7.dp).background(MaterialTheme.colorScheme.surfaceVariant.copy(alpha = .35f)))
        }

        items(state.posts, key = { it.id }) { post ->
            PostCard(
                post = post,
                onLike = { state.toggleLike(post.id) },
                onComment = { onComments(post) },
                onShare = { sharePost(context, post) },
                onSave = { state.toggleSaved(post.id) },
                onFollow = { state.toggleFollow(post.author) },
                onProfile = { onProfile(post.author) },
                onDelete = { state.deletePost(post.id) },
                onReport = { state.reportPost(post.id) }
            )
        }
        if (state.posts.isEmpty() && !state.refreshing) {
            item {
                Column(Modifier.fillMaxWidth().padding(42.dp), horizontalAlignment = Alignment.CenterHorizontally) {
                    Text("🌱", fontSize = 48.sp)
                    Text("Start the Koratlagudem feed", fontWeight = FontWeight.Black, fontSize = 19.sp, modifier = Modifier.padding(top = 10.dp))
                    Text("Share the first real village update using the + button below.", textAlign = androidx.compose.ui.text.style.TextAlign.Center, color = MaterialTheme.colorScheme.onSurfaceVariant)
                }
            }
        }
    }
}

@Composable
private fun VillagePulseCard(state: LiveSocialState) {
    val unread = state.notifications.count { !it.read }
    Surface(
        modifier = Modifier.fillMaxWidth().padding(horizontal = 14.dp, vertical = 4.dp),
        shape = RoundedCornerShape(20.dp),
        color = Color.Transparent
    ) {
        Box(
            Modifier.background(Brush.linearGradient(listOf(Color(0xFF4C1D95), Color(0xFF7C3AED), Color(0xFFDB2777))))
                .padding(18.dp)
        ) {
            Column {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Surface(color = Color.White.copy(alpha = .15f), shape = RoundedCornerShape(18.dp)) {
                        Text("●  LIVE IN OUR VILLAGE", color = Color.White, fontWeight = FontWeight.Bold, fontSize = 11.sp, modifier = Modifier.padding(horizontal = 12.dp, vertical = 8.dp))
                    }
                    Spacer(Modifier.weight(1f))
                    Icon(Icons.Default.Star, null, tint = Color.White.copy(alpha = .85f))
                }
                    Text("Namaste, ${state.currentUser?.name?.substringBefore(' ') ?: "Koratlagudem"}!", color = Color.White, fontWeight = FontWeight.Black, fontSize = 21.sp)
                Text(
                    "${state.posts.size} live posts · $unread unread notifications · Your updates are saved to the village network",
                    color = Color.White.copy(alpha = .86f), lineHeight = 20.sp, modifier = Modifier.padding(top = 5.dp)
                )
            }
        }
    }
}

@Composable
private fun StoriesStrip(stories: List<Story>, onStory: (Story) -> Unit) {
    LazyRow(contentPadding = PaddingValues(horizontal = 11.dp), modifier = Modifier.padding(vertical = 13.dp)) {
        items(stories, key = { it.id }) { story ->
            Column(
                horizontalAlignment = Alignment.CenterHorizontally,
                modifier = Modifier.width(76.dp).clickable { onStory(story) }
            ) {
                Box {
                    PersonAvatar(story.person, size = 66, ring = !story.mine, seen = story.seen)
                    if (story.mine) {
                        Box(
                            Modifier.align(Alignment.BottomEnd).size(22.dp).background(SocialPurple, CircleShape)
                                .clip(CircleShape),
                            contentAlignment = Alignment.Center
                        ) { Text("+", color = Color.White, fontWeight = FontWeight.Bold, fontSize = 16.sp) }
                    }
                }
                Text(
                    story.title,
                    maxLines = 1,
                    overflow = TextOverflow.Ellipsis,
                    style = MaterialTheme.typography.labelMedium,
                    modifier = Modifier.padding(top = 5.dp)
                )
            }
        }
    }
}

@Composable
fun ExploreScreen(
    state: LiveSocialState,
    initialFilter: String,
    contentPadding: PaddingValues,
    onComments: (SocialPost) -> Unit,
    onProfile: (Person) -> Unit
) {
    var query by rememberSaveable { mutableStateOf("") }
    var filter by rememberSaveable(initialFilter) { mutableStateOf(initialFilter) }
    val filters = listOf("All", "Alerts", "Events", "Market", "Farming", "Services")
    LaunchedEffect(query, filter) {
        delay(350)
        val apiKind = when (filter) {
            "Alerts" -> "ALERT"
            "Events" -> "EVENT"
            "Market" -> "MARKET"
            "Farming" -> "FARM"
            "Services" -> "COMMUNITY"
            else -> null
        }
        state.search(query, apiKind)
    }
    val filtered = state.explorePosts
    LazyVerticalGrid(
        columns = GridCells.Fixed(2),
        modifier = Modifier.fillMaxSize().background(MaterialTheme.colorScheme.background),
        contentPadding = PaddingValues(start = 10.dp, end = 10.dp, bottom = contentPadding.calculateBottomPadding() + 10.dp),
        horizontalArrangement = Arrangement.spacedBy(8.dp),
        verticalArrangement = Arrangement.spacedBy(8.dp)
    ) {
        item(span = { GridItemSpan(maxLineSpan) }) {
            Column(Modifier.padding(top = 12.dp)) {
                Text("Discover Koratlagudem", fontSize = 25.sp, fontWeight = FontWeight.Black, modifier = Modifier.padding(horizontal = 5.dp))
                Text("People, places, services and moments from our village", color = MaterialTheme.colorScheme.onSurfaceVariant, modifier = Modifier.padding(start = 5.dp, top = 2.dp, bottom = 12.dp))
                OutlinedTextField(
                    value = query,
                    onValueChange = { query = it },
                    modifier = Modifier.fillMaxWidth(),
                    placeholder = { Text("Search people, posts, events…") },
                    leadingIcon = { Icon(Icons.Default.Search, null) },
                    singleLine = true,
                    shape = RoundedCornerShape(16.dp),
                    colors = OutlinedTextFieldDefaults.colors(unfocusedBorderColor = MaterialTheme.colorScheme.outlineVariant)
                )
                LazyRow(horizontalArrangement = Arrangement.spacedBy(7.dp), contentPadding = PaddingValues(vertical = 10.dp)) {
                    items(filters) { item ->
                        FilterChip(selected = filter == item, onClick = { filter = item }, label = { Text(item) })
                    }
                }
            }
        }
        if (filtered.isEmpty()) {
            item(span = { GridItemSpan(maxLineSpan) }) {
                Column(Modifier.fillMaxWidth().padding(36.dp), horizontalAlignment = Alignment.CenterHorizontally) {
                    Text("🔎", fontSize = 42.sp)
                    Text("No village posts found", fontWeight = FontWeight.Bold, modifier = Modifier.padding(top = 10.dp))
                    Text("Try another word or category", color = MaterialTheme.colorScheme.onSurfaceVariant)
                }
            }
        }
        items(filtered, key = { it.id }) { post ->
            Column(
                Modifier.clip(RoundedCornerShape(14.dp)).clickable { onComments(post) }
                    .background(MaterialTheme.colorScheme.surface)
            ) {
                VillageMedia(post, compact = true)
                Row(Modifier.padding(9.dp), verticalAlignment = Alignment.CenterVertically) {
                    PersonAvatar(post.author, size = 28)
                    Column(Modifier.padding(start = 7.dp).weight(1f)) {
                        Text(post.author.name, fontWeight = FontWeight.Bold, style = MaterialTheme.typography.labelMedium, maxLines = 1, overflow = TextOverflow.Ellipsis, modifier = Modifier.clickable { onProfile(post.author) })
                        Text("♥ ${post.likes}", style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                    }
                    Icon(Icons.Default.KeyboardArrowRight, null, modifier = Modifier.size(18.dp))
                }
            }
        }
        item(span = { GridItemSpan(maxLineSpan) }) {
            Surface(shape = RoundedCornerShape(18.dp), color = SocialPurple.copy(alpha = .08f), modifier = Modifier.padding(top = 8.dp)) {
                Row(Modifier.padding(16.dp), verticalAlignment = Alignment.CenterVertically) {
                    Box(Modifier.size(46.dp).background(SocialPurple, CircleShape), contentAlignment = Alignment.Center) {
                        Icon(Icons.Default.Notifications, null, tint = Color.White)
                    }
                    Column(Modifier.padding(horizontal = 12.dp).weight(1f)) {
                        Text("Need to share something important?", fontWeight = FontWeight.Bold)
                        Text("Post responsibly and never share private household details.", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                    }
                }
            }
        }
    }
}
