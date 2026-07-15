package com.koratlagudem.managramam.social

enum class PostKind(val label: String, val telugu: String, val emoji: String) {
    COMMUNITY("Community", "మన ఊరు", "🌿"),
    ALERT("Village alert", "గ్రామ సమాచారం", "📢"),
    MARKET("Marketplace", "సంత", "🛍️"),
    EVENT("Event", "కార్యక్రమం", "🎉"),
    FARM("Farming", "వ్యవసాయం", "🌾"),
    ACHIEVEMENT("Achievement", "విజయం", "🏆"),
    STORY("Story", "కథ", "📷");

    companion object {
        fun fromApi(value: String): PostKind = entries.firstOrNull { it.name == value.uppercase() } ?: COMMUNITY
    }
}

data class Person(
    val id: String,
    val name: String,
    val handle: String,
    val initials: String,
    val verified: Boolean = false,
    val colors: List<Long>,
    val bio: String = "",
    val location: String = "Koratlagudem",
    val avatarUrl: String? = null,
    val followersCount: Int = 0,
    val followingCount: Int = 0,
    val isFollowing: Boolean = false,
    val isSelf: Boolean = false,
    val email: String = ""
)

data class Story(
    val id: String,
    val person: Person,
    val title: String,
    val subtitle: String,
    val mediaUrl: String? = null,
    val seen: Boolean = false,
    val mine: Boolean = false
)

data class SocialPost(
    val id: String,
    val author: Person,
    val kind: PostKind,
    val caption: String,
    val location: String,
    val time: String,
    val createdAt: String,
    val likes: Int,
    val comments: Int,
    val colors: List<Long>,
    val visualTitle: String,
    val visualSubtitle: String,
    val liked: Boolean = false,
    val saved: Boolean = false,
    val following: Boolean = false,
    val video: Boolean = false,
    val mine: Boolean = false,
    val mediaUrl: String? = null,
    val mediaType: String? = null,
    val visibility: String = "VILLAGE"
)

data class SocialComment(
    val id: String,
    val person: Person,
    val text: String,
    val time: String,
    val createdAt: String,
    val mine: Boolean = false
)

data class VillageNotification(
    val id: String,
    val person: Person?,
    val message: String,
    val time: String,
    val createdAt: String,
    val kind: String,
    val important: Boolean = false,
    val read: Boolean = false
)

data class Conversation(
    val id: String,
    val person: Person,
    val preview: String,
    val time: String,
    val createdAt: String,
    val unread: Int = 0,
    val online: Boolean = false
)

data class ChatMessage(
    val id: String,
    val text: String,
    val mine: Boolean,
    val time: String,
    val createdAt: String,
    val read: Boolean = false
)

data class AuthResult(val token: String, val user: Person)

enum class SessionStatus { CHECKING, SIGNED_OUT, SIGNED_IN }

fun colorsFor(seed: String): List<Long> {
    val palettes = listOf(
        listOf(0xFF6D28D9, 0xFFEC4899),
        listOf(0xFF0F766E, 0xFF22C55E),
        listOf(0xFFF59E0B, 0xFFEF4444),
        listOf(0xFF0284C7, 0xFF6366F1),
        listOf(0xFF7C3AED, 0xFFDB2777),
        listOf(0xFF0891B2, 0xFF2563EB)
    )
    return palettes[(seed.hashCode() and Int.MAX_VALUE) % palettes.size]
}

fun initialsFor(name: String): String = name.trim().split(Regex("\\s+")).filter { it.isNotBlank() }
    .take(2).joinToString("") { it.first().uppercase() }.ifBlank { "MK" }
