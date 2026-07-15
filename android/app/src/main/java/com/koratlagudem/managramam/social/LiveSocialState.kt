package com.koratlagudem.managramam.social

import android.content.Context
import android.net.Uri
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateListOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.launch

class LiveSocialState(context: Context) {
    private val api = ApiClient(context.applicationContext)
    private val scope = CoroutineScope(SupervisorJob() + Dispatchers.Main.immediate)

    var sessionStatus by mutableStateOf(SessionStatus.CHECKING)
        private set
    var currentUser by mutableStateOf<Person?>(null)
        private set
    var busy by mutableStateOf(false)
        private set
    var refreshing by mutableStateOf(false)
        private set
    var message by mutableStateOf<String?>(null)
        private set

    val posts = mutableStateListOf<SocialPost>()
    val explorePosts = mutableStateListOf<SocialPost>()
    val profilePosts = mutableStateListOf<SocialPost>()
    val savedPosts = mutableStateListOf<SocialPost>()
    val stories = mutableStateListOf<Story>()
    val comments = mutableStateListOf<SocialComment>()
    val notifications = mutableStateListOf<VillageNotification>()
    val conversations = mutableStateListOf<Conversation>()
    val chatMessages = mutableStateListOf<ChatMessage>()

    init {
        if (api.token.isNullOrBlank()) {
            sessionStatus = SessionStatus.SIGNED_OUT
        } else {
            scope.launch {
                try {
                    currentUser = api.me()
                    sessionStatus = SessionStatus.SIGNED_IN
                    refreshAll()
                } catch (error: Exception) {
                    api.clearSession()
                    sessionStatus = SessionStatus.SIGNED_OUT
                    message = "Please sign in again."
                }
            }
        }
    }

    fun clearMessage() { message = null }

    fun login(email: String, password: String) {
        if (busy) return
        busy = true
        message = null
        scope.launch {
            try {
                currentUser = api.login(email, password).user
                sessionStatus = SessionStatus.SIGNED_IN
                refreshAll()
            } catch (error: Exception) {
                handle(error)
            } finally {
                busy = false
            }
        }
    }

    fun register(email: String, password: String, name: String, handle: String) {
        if (busy) return
        busy = true
        message = null
        scope.launch {
            try {
                currentUser = api.register(email, password, name, handle).user
                sessionStatus = SessionStatus.SIGNED_IN
                refreshAll()
            } catch (error: Exception) {
                handle(error)
            } finally {
                busy = false
            }
        }
    }

    fun logout() {
        api.clearSession()
        currentUser = null
        posts.clear(); explorePosts.clear(); profilePosts.clear(); savedPosts.clear(); stories.clear(); comments.clear(); notifications.clear(); conversations.clear(); chatMessages.clear()
        sessionStatus = SessionStatus.SIGNED_OUT
    }

    fun refreshAll() {
        if (sessionStatus != SessionStatus.SIGNED_IN || refreshing) return
        refreshing = true
        scope.launch {
            try {
                currentUser = api.me()
                posts.replaceWith(api.feed())
                currentUser?.let { profilePosts.replaceWith(api.userPosts(it.id)) }
                savedPosts.replaceWith(api.savedPosts())
                explorePosts.replaceWith(api.explore())
                stories.replaceWith(api.stories())
                notifications.replaceWith(api.notifications())
                conversations.replaceWith(api.conversations())
            } catch (error: Exception) {
                handle(error)
            } finally {
                refreshing = false
            }
        }
    }

    fun search(query: String, kind: String? = null) {
        scope.launch {
            try {
                explorePosts.replaceWith(api.explore(query, kind))
            } catch (error: Exception) { handle(error) }
        }
    }

    fun loadProfile(userId: String) {
        profilePosts.clear()
        scope.launch {
            try { profilePosts.replaceWith(api.userPosts(userId)) }
            catch (error: Exception) { handle(error) }
        }
    }

    fun updateProfile(name: String, bio: String, location: String, done: (Boolean) -> Unit = {}) {
        if (busy) return
        busy = true
        scope.launch {
            try {
                currentUser = api.updateProfile(name, bio, location)
                message = "Profile updated"
                done(true)
                refreshAll()
            } catch (error: Exception) {
                handle(error)
                done(false)
            } finally { busy = false }
        }
    }

    fun uploadAvatar(uri: Uri) {
        if (busy) return
        busy = true
        scope.launch {
            try {
                currentUser = api.uploadAvatar(uri)
                message = "Profile photo updated"
            } catch (error: Exception) { handle(error) }
            finally { busy = false }
        }
    }

    fun publish(caption: String, kind: PostKind, location: String, visibility: String, media: Uri?, done: (Boolean) -> Unit) {
        if (busy) return
        busy = true
        scope.launch {
            try {
                val created = api.createPost(caption, kind, location, visibility, media)
                if (kind == PostKind.STORY) stories.add(0, Story(created.id, created.author, created.author.name, created.caption, created.mediaUrl, mine = true))
                else {
                    posts.add(0, created)
                    profilePosts.add(0, created)
                }
                explorePosts.add(0, created)
                message = if (kind == PostKind.STORY) "Story shared" else "Post shared"
                done(true)
            } catch (error: Exception) {
                handle(error)
                done(false)
            } finally { busy = false }
        }
    }

    fun toggleLike(postId: String) {
        updatePost(postId) { it.copy(liked = !it.liked, likes = it.likes + if (it.liked) -1 else 1) }
        scope.launch {
            try { api.toggleLike(postId) }
            catch (error: Exception) { updatePost(postId) { it.copy(liked = !it.liked, likes = it.likes + if (it.liked) -1 else 1) }; handle(error) }
        }
    }

    fun toggleSaved(postId: String) {
        updatePost(postId) { it.copy(saved = !it.saved) }
        scope.launch {
            try { api.toggleSave(postId); savedPosts.replaceWith(api.savedPosts()) }
            catch (error: Exception) { updatePost(postId) { it.copy(saved = !it.saved) }; handle(error) }
        }
    }

    fun toggleFollow(person: Person) {
        if (person.isSelf) return
        val next = !person.isFollowing
        replacePerson(person.id) { it.copy(isFollowing = next) }
        scope.launch {
            try { api.toggleFollow(person.id) }
            catch (error: Exception) { replacePerson(person.id) { it.copy(isFollowing = !next) }; handle(error) }
        }
    }

    fun deletePost(postId: String) {
        scope.launch {
            try {
                api.deletePost(postId)
                posts.removeAll { it.id == postId }
                explorePosts.removeAll { it.id == postId }
                profilePosts.removeAll { it.id == postId }
                savedPosts.removeAll { it.id == postId }
                message = "Post deleted"
            } catch (error: Exception) { handle(error) }
        }
    }

    fun reportPost(postId: String) {
        scope.launch {
            try { api.reportPost(postId); message = "Report sent for moderator review" }
            catch (error: Exception) { handle(error) }
        }
    }

    fun loadComments(postId: String) {
        comments.clear()
        scope.launch {
            try { comments.replaceWith(api.comments(postId)) }
            catch (error: Exception) { handle(error) }
        }
    }

    fun addComment(postId: String, text: String) {
        if (text.isBlank()) return
        scope.launch {
            try {
                comments.add(api.addComment(postId, text))
                updatePost(postId) { it.copy(comments = it.comments + 1) }
            } catch (error: Exception) { handle(error) }
        }
    }

    fun markNotificationsRead() {
        notifications.indices.forEach { index -> notifications[index] = notifications[index].copy(read = true) }
        scope.launch { try { api.markNotificationsRead() } catch (error: Exception) { handle(error) } }
    }

    fun loadMessages(peerId: String) {
        chatMessages.clear()
        scope.launch {
            try { chatMessages.replaceWith(api.messages(peerId)); conversations.replaceWith(api.conversations()) }
            catch (error: Exception) { handle(error) }
        }
    }

    fun sendMessage(peerId: String, text: String) {
        if (text.isBlank()) return
        scope.launch {
            try {
                chatMessages.add(api.sendMessage(peerId, text))
                conversations.replaceWith(api.conversations())
            } catch (error: Exception) { handle(error) }
        }
    }

    private fun updatePost(id: String, transform: (SocialPost) -> SocialPost) {
        listOf(posts, explorePosts, profilePosts, savedPosts).forEach { list ->
            val index = list.indexOfFirst { it.id == id }
            if (index >= 0) list[index] = transform(list[index])
        }
    }

    private fun replacePerson(id: String, transform: (Person) -> Person) {
        listOf(posts, explorePosts, profilePosts, savedPosts).forEach { list ->
            list.indices.forEach { index ->
                val post = list[index]
                if (post.author.id == id) {
                    val author = transform(post.author)
                    list[index] = post.copy(author = author, following = author.isFollowing || author.isSelf)
                }
            }
        }
        stories.indices.forEach { index -> if (stories[index].person.id == id) stories[index] = stories[index].copy(person = transform(stories[index].person)) }
    }

    private fun handle(error: Exception) {
        if (error is ApiException && error.statusCode == 401) {
            logout()
            message = "Your session expired. Please sign in again."
        } else {
            message = error.message ?: "Something went wrong. Please try again."
        }
    }
}

private fun <T> androidx.compose.runtime.snapshots.SnapshotStateList<T>.replaceWith(items: List<T>) {
    clear()
    addAll(items)
}
