package com.koratlagudem.managramam.social

import androidx.activity.compose.BackHandler
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.offset
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.AddCircle
import androidx.compose.material.icons.filled.Home
import androidx.compose.material.icons.filled.PlayArrow
import androidx.compose.material.icons.filled.Person
import androidx.compose.material.icons.filled.Search
import androidx.compose.material.icons.outlined.AddCircle
import androidx.compose.material.icons.outlined.Home
import androidx.compose.material.icons.outlined.PlayArrow
import androidx.compose.material.icons.outlined.Person
import androidx.compose.material.icons.outlined.Search
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.NavigationBar
import androidx.compose.material3.NavigationBarItem
import androidx.compose.material3.NavigationBarItemDefaults
import androidx.compose.material3.Scaffold
import androidx.compose.material3.SnackbarHost
import androidx.compose.material3.SnackbarHostState
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.unit.dp
import com.koratlagudem.managramam.ui.theme.KoratlagudemTheme

enum class SocialDestination(val label: String) {
    HOME("Home"), EXPLORE("Explore"), CREATE("Create"), REELS("Reels"), PROFILE("Profile")
}

private data class NavVisual(val selected: ImageVector, val unselected: ImageVector)

@Composable
fun ManaKoratlagudemApp() {
    val context = LocalContext.current
    val state = remember { LiveSocialState(context) }
    val snackbar = remember { SnackbarHostState() }
    var destination by rememberSaveable { mutableStateOf(SocialDestination.HOME) }
    var showCreate by rememberSaveable { mutableStateOf(false) }
    var showNotifications by rememberSaveable { mutableStateOf(false) }
    var showMessages by rememberSaveable { mutableStateOf(false) }
    var activeChat by remember { mutableStateOf<Conversation?>(null) }
    var selectedStory by remember { mutableStateOf<Story?>(null) }
    var commentsFor by remember { mutableStateOf<SocialPost?>(null) }
    var viewedProfile by remember { mutableStateOf<Person?>(null) }
    var exploreFilter by rememberSaveable { mutableStateOf("All") }
    var darkMode by rememberSaveable { mutableStateOf(false) }

    LaunchedEffect(state.message, state.sessionStatus) {
        if (state.sessionStatus == SessionStatus.SIGNED_IN) {
            state.message?.let { snackbar.showSnackbar(it); state.clearMessage() }
        }
    }
    LaunchedEffect(activeChat?.id) {
        activeChat?.let { state.loadMessages(it.person.id) }
    }
    LaunchedEffect(viewedProfile?.id) {
        viewedProfile?.let { state.loadProfile(it.id) }
    }

    val hasOverlay = showCreate || showNotifications || showMessages || activeChat != null || viewedProfile != null
    BackHandler(enabled = hasOverlay) {
        when {
            activeChat != null -> activeChat = null
            viewedProfile != null -> viewedProfile = null
            showCreate -> showCreate = false
            showNotifications -> showNotifications = false
            showMessages -> showMessages = false
        }
    }

    KoratlagudemTheme(darkTheme = darkMode) {
        when (state.sessionStatus) {
            SessionStatus.CHECKING -> LiveLoadingScreen()
            SessionStatus.SIGNED_OUT -> AuthScreen(state)
            SessionStatus.SIGNED_IN -> when {
            showCreate -> CreatePostScreen(
                onClose = { showCreate = false },
                user = state.currentUser!!,
                busy = state.busy,
                onPublish = { caption, kind, location, visibility, media ->
                    state.publish(caption, kind, location, visibility, media) { success ->
                        if (success) {
                            destination = SocialDestination.HOME
                            showCreate = false
                        }
                    }
                }
            )

            activeChat != null -> ChatScreen(
                conversation = activeChat!!,
                messages = state.chatMessages,
                onBack = { activeChat = null },
                onSend = { state.sendMessage(activeChat!!.person.id, it) }
            )

            showMessages -> MessagesScreen(
                conversations = state.conversations,
                onBack = { showMessages = false },
                onConversation = { activeChat = it }
            )

            showNotifications -> NotificationsScreen(
                notifications = state.notifications,
                onBack = { showNotifications = false },
                onMarkRead = state::markNotificationsRead
            )

            viewedProfile != null -> PublicProfileScreen(
                person = viewedProfile!!,
                posts = state.profilePosts,
                onBack = { viewedProfile = null },
                onFollow = {
                    viewedProfile?.let { person ->
                        state.toggleFollow(person)
                        viewedProfile = person.copy(
                            isFollowing = !person.isFollowing,
                            followersCount = (person.followersCount + if (person.isFollowing) -1 else 1).coerceAtLeast(0)
                        )
                    }
                },
                onMessage = {
                    activeChat = state.conversations.firstOrNull { it.person.id == viewedProfile!!.id }
                        ?: Conversation(viewedProfile!!.id, viewedProfile!!, "Start a conversation", "now", "", online = true)
                }
            )

            else -> Scaffold(
                modifier = Modifier.fillMaxSize(),
                snackbarHost = { SnackbarHost(snackbar) },
                bottomBar = {
                    SocialNavigationBar(destination) { selected ->
                        if (selected == SocialDestination.CREATE) showCreate = true else destination = selected
                    }
                }
            ) { innerPadding ->
                Box(Modifier.fillMaxSize()) {
                    when (destination) {
                        SocialDestination.HOME -> HomeScreen(
                            state = state,
                            contentPadding = innerPadding,
                            onNotifications = { showNotifications = true },
                            onMessages = { showMessages = true },
                            onStory = { selectedStory = it },
                            onComments = { state.loadComments(it.id); commentsFor = it },
                            onProfile = { viewedProfile = it },
                            onQuickAction = { filter ->
                                exploreFilter = filter
                                destination = SocialDestination.EXPLORE
                            }
                        )

                        SocialDestination.EXPLORE -> ExploreScreen(
                            state = state,
                            initialFilter = exploreFilter,
                            contentPadding = innerPadding,
                            onComments = { state.loadComments(it.id); commentsFor = it },
                            onProfile = { viewedProfile = it }
                        )

                        SocialDestination.REELS -> ReelsScreen(
                            state = state,
                            contentPadding = innerPadding,
                            onComments = { state.loadComments(it.id); commentsFor = it },
                            onProfile = { viewedProfile = it }
                        )

                        SocialDestination.PROFILE -> ProfileScreen(
                            state = state,
                            contentPadding = innerPadding,
                            darkMode = darkMode,
                            onDarkMode = { darkMode = !darkMode },
                            onCreate = { showCreate = true }
                        )

                        SocialDestination.CREATE -> Unit
                    }
                }
            }
            }
        }

        selectedStory?.let { story -> StoryViewer(story, onClose = { selectedStory = null }) }
        commentsFor?.let { post ->
            CommentsSheet(
                post = post,
                currentUser = state.currentUser ?: return@let,
                comments = state.comments,
                onDismiss = { commentsFor = null },
                onAdd = { text -> state.addComment(post.id, text) }
            )
        }
    }
}

@Composable
private fun SocialNavigationBar(selected: SocialDestination, onSelect: (SocialDestination) -> Unit) {
    val visuals = mapOf(
        SocialDestination.HOME to NavVisual(Icons.Default.Home, Icons.Outlined.Home),
        SocialDestination.EXPLORE to NavVisual(Icons.Default.Search, Icons.Outlined.Search),
        SocialDestination.CREATE to NavVisual(Icons.Default.AddCircle, Icons.Outlined.AddCircle),
        SocialDestination.REELS to NavVisual(Icons.Default.PlayArrow, Icons.Outlined.PlayArrow),
        SocialDestination.PROFILE to NavVisual(Icons.Default.Person, Icons.Outlined.Person)
    )
    NavigationBar(containerColor = MaterialTheme.colorScheme.surface, tonalElevation = 2.dp) {
        SocialDestination.entries.forEach { item ->
            val isSelected = selected == item
            NavigationBarItem(
                selected = isSelected,
                onClick = { onSelect(item) },
                icon = {
                    Box(contentAlignment = Alignment.Center) {
                        Icon(
                            if (isSelected) visuals.getValue(item).selected else visuals.getValue(item).unselected,
                            contentDescription = item.label,
                            modifier = Modifier.size(if (item == SocialDestination.CREATE) 29.dp else 26.dp)
                        )
                        if (item == SocialDestination.CREATE) {
                            Box(
                                Modifier.align(Alignment.TopEnd).offset(x = 2.dp, y = (-2).dp).size(7.dp)
                                    .background(SocialPink, CircleShape)
                            )
                        }
                    }
                },
                colors = NavigationBarItemDefaults.colors(
                    selectedIconColor = SocialPurple,
                    indicatorColor = SocialPurple.copy(alpha = .10f),
                    unselectedIconColor = MaterialTheme.colorScheme.onSurfaceVariant
                )
            )
        }
    }
}
