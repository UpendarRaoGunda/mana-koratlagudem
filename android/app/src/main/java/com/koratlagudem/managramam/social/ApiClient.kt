package com.koratlagudem.managramam.social

import android.content.Context
import android.net.Uri
import com.koratlagudem.managramam.BuildConfig
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import okhttp3.MediaType.Companion.toMediaTypeOrNull
import okhttp3.HttpUrl.Companion.toHttpUrl
import okhttp3.MultipartBody
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.RequestBody.Companion.toRequestBody
import org.json.JSONArray
import org.json.JSONObject
import java.time.Duration
import java.time.Instant
import java.util.concurrent.TimeUnit

class ApiException(message: String, val statusCode: Int = 0) : Exception(message)

class ApiClient(private val context: Context) {
    private val baseUrl = BuildConfig.API_BASE_URL.trimEnd('/')
    private val preferences = context.getSharedPreferences("mana_live_session", Context.MODE_PRIVATE)
    private val http = OkHttpClient.Builder()
        .connectTimeout(25, TimeUnit.SECONDS)
        .readTimeout(60, TimeUnit.SECONDS)
        .writeTimeout(60, TimeUnit.SECONDS)
        .build()

    var token: String?
        get() = preferences.getString("access_token", null)
        private set(value) {
            preferences.edit().apply {
                if (value == null) remove("access_token") else putString("access_token", value)
            }.apply()
        }

    fun clearSession() { token = null }

    private fun absolute(path: String?): String? = when {
        path.isNullOrBlank() -> null
        path.startsWith("http://") || path.startsWith("https://") -> path
        else -> "$baseUrl/${path.trimStart('/')}"
    }

    private fun requestBuilder(path: String): Request.Builder {
        val builder = Request.Builder().url("$baseUrl/${path.trimStart('/')}")
            .header("Accept", "application/json")
        token?.let { builder.header("Authorization", "Bearer $it") }
        return builder
    }

    private suspend fun execute(request: Request): JSONObject = withContext(Dispatchers.IO) {
        http.newCall(request).execute().use { response ->
            val text = response.body?.string().orEmpty()
            if (!response.isSuccessful) {
                val detail = runCatching { JSONObject(text).optString("detail") }.getOrNull()
                    ?.takeIf { it.isNotBlank() } ?: "Request failed (${response.code})"
                throw ApiException(detail, response.code)
            }
            if (text.isBlank()) JSONObject() else JSONObject(text)
        }
    }

    private fun jsonBody(json: JSONObject) = json.toString().toRequestBody("application/json; charset=utf-8".toMediaTypeOrNull())

    suspend fun register(email: String, password: String, name: String, handle: String): AuthResult {
        val payload = JSONObject().put("email", email.trim()).put("password", password)
            .put("display_name", name.trim()).put("handle", handle.trim().removePrefix("@"))
        val json = execute(requestBuilder("/api/auth/register").post(jsonBody(payload)).build())
        token = json.getString("token")
        return AuthResult(token!!, parsePerson(json.getJSONObject("user")))
    }

    suspend fun login(email: String, password: String): AuthResult {
        val payload = JSONObject().put("email", email.trim()).put("password", password)
        val json = execute(requestBuilder("/api/auth/login").post(jsonBody(payload)).build())
        token = json.getString("token")
        return AuthResult(token!!, parsePerson(json.getJSONObject("user")))
    }

    suspend fun me(): Person = parsePerson(execute(requestBuilder("/api/users/me").get().build()))

    suspend fun updateProfile(name: String, bio: String, location: String): Person {
        val payload = JSONObject().put("display_name", name.trim()).put("bio", bio.trim()).put("location", location.trim())
        return parsePerson(execute(requestBuilder("/api/users/me").put(jsonBody(payload)).build()))
    }

    suspend fun uploadAvatar(uri: Uri): Person {
        val resolver = context.contentResolver
        val bytes = withContext(Dispatchers.IO) { resolver.openInputStream(uri)?.use { it.readBytes() } }
            ?: throw ApiException("Could not read the selected image")
        if (bytes.size > 10 * 1024 * 1024) throw ApiException("Avatar must be 10 MB or smaller")
        val type = resolver.getType(uri) ?: "image/jpeg"
        val body = MultipartBody.Builder().setType(MultipartBody.FORM)
            .addFormDataPart("avatar", uri.lastPathSegment ?: "avatar.jpg", bytes.toRequestBody(type.toMediaTypeOrNull()))
            .build()
        return parsePerson(execute(requestBuilder("/api/users/me/avatar").post(body).build()))
    }

    suspend fun feed(): List<SocialPost> = parsePosts(execute(requestBuilder("/api/feed").get().build()).getJSONArray("items"))

    suspend fun userPosts(userId: String): List<SocialPost> = parsePosts(
        execute(requestBuilder("/api/users/$userId/posts").get().build()).getJSONArray("items")
    )

    suspend fun savedPosts(): List<SocialPost> = parsePosts(
        execute(requestBuilder("/api/saved").get().build()).getJSONArray("items")
    )

    suspend fun stories(): List<Story> {
        val posts = parsePosts(execute(requestBuilder("/api/stories").get().build()).getJSONArray("items"))
        return posts.map { post -> Story(post.id, post.author, post.author.name, post.caption, post.mediaUrl, mine = post.mine) }
    }

    suspend fun explore(query: String = "", kind: String? = null): List<SocialPost> {
        val url = "$baseUrl/api/explore".toHttpUrl().newBuilder().addQueryParameter("q", query)
            .apply { kind?.takeIf { it.isNotBlank() && it != "All" }?.let { addQueryParameter("kind", it) } }.build()
        return parsePosts(execute(Request.Builder().url(url).header("Accept", "application/json")
            .apply { token?.let { header("Authorization", "Bearer $it") } }.get().build()).getJSONArray("posts"))
    }

    suspend fun createPost(caption: String, kind: PostKind, location: String, visibility: String, mediaUri: Uri?): SocialPost {
        val body = MultipartBody.Builder().setType(MultipartBody.FORM)
            .addFormDataPart("caption", caption.trim())
            .addFormDataPart("kind", kind.name)
            .addFormDataPart("location", location.trim())
            .addFormDataPart("visibility", visibility.uppercase())
        if (mediaUri != null) {
            val resolver = context.contentResolver
            val bytes = withContext(Dispatchers.IO) { resolver.openInputStream(mediaUri)?.use { it.readBytes() } }
                ?: throw ApiException("Could not read the selected media")
            if (bytes.size > 10 * 1024 * 1024) throw ApiException("Media must be 10 MB or smaller")
            val type = resolver.getType(mediaUri) ?: "image/jpeg"
            body.addFormDataPart("media", mediaUri.lastPathSegment ?: "village-media", bytes.toRequestBody(type.toMediaTypeOrNull()))
        }
        return parsePost(execute(requestBuilder("/api/posts").post(body.build()).build()))
    }

    suspend fun toggleLike(postId: String) { execute(requestBuilder("/api/posts/$postId/like").post(jsonBody(JSONObject())).build()) }
    suspend fun toggleSave(postId: String) { execute(requestBuilder("/api/posts/$postId/save").post(jsonBody(JSONObject())).build()) }
    suspend fun toggleFollow(userId: String) { execute(requestBuilder("/api/users/$userId/follow").post(jsonBody(JSONObject())).build()) }
    suspend fun deletePost(postId: String) { execute(requestBuilder("/api/posts/$postId").delete().build()) }
    suspend fun reportPost(postId: String) {
        val payload = JSONObject().put("target_type", "post").put("target_id", postId)
            .put("reason", "Community member requested moderator review")
        execute(requestBuilder("/api/reports").post(jsonBody(payload)).build())
    }

    suspend fun comments(postId: String): List<SocialComment> {
        val items = execute(requestBuilder("/api/posts/$postId/comments").get().build()).getJSONArray("items")
        return buildList { for (index in 0 until items.length()) add(parseComment(items.getJSONObject(index))) }
    }

    suspend fun addComment(postId: String, text: String): SocialComment {
        val payload = JSONObject().put("text", text.trim())
        return parseComment(execute(requestBuilder("/api/posts/$postId/comments").post(jsonBody(payload)).build()))
    }

    suspend fun notifications(): List<VillageNotification> {
        val items = execute(requestBuilder("/api/notifications").get().build()).getJSONArray("items")
        return buildList {
            for (index in 0 until items.length()) {
                val item = items.getJSONObject(index)
                val actor = item.optJSONObject("actor")?.let(::parsePerson)
                val created = item.optString("created_at")
                val kind = item.optString("kind", "INFO")
                add(VillageNotification(item.getString("id"), actor, item.optString("message"), relativeTime(created), created, kind, kind == "ALERT", item.optBoolean("read")))
            }
        }
    }

    suspend fun markNotificationsRead() { execute(requestBuilder("/api/notifications/read").post(jsonBody(JSONObject())).build()) }

    suspend fun conversations(): List<Conversation> {
        val items = execute(requestBuilder("/api/conversations").get().build()).getJSONArray("items")
        return buildList {
            for (index in 0 until items.length()) {
                val item = items.getJSONObject(index)
                val created = item.optString("created_at")
                add(Conversation(item.getString("id"), parsePerson(item.getJSONObject("person")), item.optString("preview"), relativeTime(created), created, item.optInt("unread_count")))
            }
        }
    }

    suspend fun messages(peerId: String): List<ChatMessage> {
        val items = execute(requestBuilder("/api/conversations/$peerId/messages").get().build()).getJSONArray("items")
        return buildList {
            for (index in 0 until items.length()) {
                val item = items.getJSONObject(index)
                val created = item.optString("created_at")
                add(ChatMessage(item.getString("id"), item.optString("text"), item.optBoolean("mine"), relativeTime(created), created, item.optBoolean("read")))
            }
        }
    }

    suspend fun sendMessage(peerId: String, text: String): ChatMessage {
        val payload = JSONObject().put("text", text.trim())
        val item = execute(requestBuilder("/api/conversations/$peerId/messages").post(jsonBody(payload)).build())
        val created = item.optString("created_at")
        return ChatMessage(item.getString("id"), item.optString("text"), true, relativeTime(created), created, item.optBoolean("read"))
    }

    private fun parsePosts(items: JSONArray): List<SocialPost> = buildList {
        for (index in 0 until items.length()) add(parsePost(items.getJSONObject(index)))
    }

    private fun parsePost(item: JSONObject): SocialPost {
        val author = parsePerson(item.getJSONObject("author"))
        val kind = PostKind.fromApi(item.optString("kind"))
        val created = item.optString("created_at")
        val caption = item.optString("caption")
        val mediaType = item.optString("media_type").takeIf { it.isNotBlank() && it != "null" }
        return SocialPost(
            id = item.getString("id"), author = author, kind = kind, caption = caption,
            location = item.optString("location", "Koratlagudem"), time = relativeTime(created), createdAt = created,
            likes = item.optInt("likes_count"), comments = item.optInt("comments_count"),
            colors = colorsFor(item.getString("id") + kind.name), visualTitle = kind.label.uppercase(),
            visualSubtitle = caption.take(70), liked = item.optBoolean("liked"), saved = item.optBoolean("saved"),
            following = author.isFollowing || author.isSelf, video = mediaType?.startsWith("video/") == true,
            mine = item.optBoolean("mine"), mediaUrl = absolute(item.optString("media_url")), mediaType = mediaType,
            visibility = item.optString("visibility", "VILLAGE")
        )
    }

    private fun parseComment(item: JSONObject): SocialComment {
        val created = item.optString("created_at")
        val person = item.optJSONObject("author")?.let(::parsePerson)
            ?: Person("deleted", "Deleted member", "deleted", "DM", colors = colorsFor("deleted"))
        return SocialComment(item.getString("id"), person, item.optString("text"), relativeTime(created), created, item.optBoolean("mine"))
    }

    private fun parsePerson(item: JSONObject): Person {
        val name = item.optString("display_name", "Village member")
        val handle = item.optString("handle", "member")
        return Person(
            id = item.getString("id"), name = name, handle = "@${handle.removePrefix("@")}", initials = initialsFor(name),
            verified = item.optBoolean("verified"), colors = colorsFor(handle), bio = item.optString("bio"),
            location = item.optString("location", "Koratlagudem"), avatarUrl = absolute(item.optString("avatar_url")),
            followersCount = item.optInt("followers_count"), followingCount = item.optInt("following_count"),
            isFollowing = item.optBoolean("is_following"), isSelf = item.optBoolean("is_self"), email = item.optString("email")
        )
    }
}

fun relativeTime(value: String): String {
    if (value.isBlank()) return "now"
    return runCatching {
        val duration = Duration.between(Instant.parse(value), Instant.now())
        when {
            duration.toMinutes() < 1 -> "now"
            duration.toHours() < 1 -> "${duration.toMinutes()} min"
            duration.toDays() < 1 -> "${duration.toHours()} hr"
            duration.toDays() < 7 -> "${duration.toDays()} d"
            else -> "${duration.toDays() / 7} wk"
        }
    }.getOrDefault("recently")
}
