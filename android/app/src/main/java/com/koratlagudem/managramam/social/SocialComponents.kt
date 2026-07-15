package com.koratlagudem.managramam.social

import android.content.Context
import android.content.Intent
import androidx.compose.animation.animateColorAsState
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.aspectRatio
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.MailOutline
import androidx.compose.material.icons.filled.CheckCircle
import androidx.compose.material.icons.filled.Favorite
import androidx.compose.material.icons.filled.MoreVert
import androidx.compose.material.icons.filled.PlayArrow
import androidx.compose.material.icons.filled.Send
import androidx.compose.material.icons.outlined.Star
import androidx.compose.material.icons.outlined.FavoriteBorder
import androidx.compose.material3.AssistChip
import androidx.compose.material3.AssistChipDefaults
import androidx.compose.material3.DropdownMenu
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import kotlin.math.min
import coil.compose.AsyncImage

val SocialPurple = Color(0xFF6D28D9)
val SocialPink = Color(0xFFEC4899)
val SocialGreen = Color(0xFF0F766E)
val SocialRed = Color(0xFFE11D48)
val SocialGold = Color(0xFFF59E0B)

@Composable
fun PersonAvatar(
    person: Person,
    modifier: Modifier = Modifier,
    size: Int = 42,
    ring: Boolean = false,
    seen: Boolean = false,
    online: Boolean = false
) {
    val ringBrush = if (seen) {
        Brush.linearGradient(listOf(Color(0xFFB7B1BD), Color(0xFFDDD7E2)))
    } else {
        Brush.sweepGradient(listOf(SocialGold, SocialPink, SocialPurple, SocialGold))
    }
    Box(modifier = modifier.size(size.dp), contentAlignment = Alignment.Center) {
        if (ring) {
            Box(
                Modifier.fillMaxSize().background(ringBrush, CircleShape).padding(3.dp)
                    .background(MaterialTheme.colorScheme.surface, CircleShape)
            )
        }
        Box(
            modifier = Modifier.size((size - if (ring) 8 else 0).dp)
                .background(Brush.linearGradient(person.colors.map(::Color)), CircleShape),
            contentAlignment = Alignment.Center
        ) {
            if (person.avatarUrl != null) {
                AsyncImage(
                    model = person.avatarUrl,
                    contentDescription = "${person.name} profile photo",
                    contentScale = ContentScale.Crop,
                    modifier = Modifier.fillMaxSize().clip(CircleShape)
                )
            } else {
                Text(person.initials, color = Color.White, fontWeight = FontWeight.Bold, fontSize = (size / 3).sp)
            }
        }
        if (online) {
            Box(
                Modifier.align(Alignment.BottomEnd).size((size / 3).dp)
                    .background(Color(0xFF22C55E), CircleShape)
                    .border(2.dp, MaterialTheme.colorScheme.surface, CircleShape)
            )
        }
    }
}

@Composable
fun VerifiedName(person: Person, modifier: Modifier = Modifier, maxLines: Int = 1) {
    Row(modifier, verticalAlignment = Alignment.CenterVertically) {
        Text(
            person.name,
            style = MaterialTheme.typography.titleSmall,
            fontWeight = FontWeight.Bold,
            maxLines = maxLines,
            overflow = TextOverflow.Ellipsis
        )
        if (person.verified) {
            Icon(
                Icons.Default.CheckCircle,
                contentDescription = "Verified",
                tint = Color(0xFF1689F5),
                modifier = Modifier.padding(start = 4.dp).size(15.dp)
            )
        }
    }
}

@Composable
fun VillageMedia(
    post: SocialPost,
    modifier: Modifier = Modifier,
    compact: Boolean = false,
    onDoubleTapLike: (() -> Unit)? = null
) {
    val colors = post.colors.map(::Color)
    Box(
        modifier = modifier
            .fillMaxWidth()
            .then(if (compact) Modifier.aspectRatio(0.86f) else Modifier.aspectRatio(1.08f))
            .background(Brush.linearGradient(colors), RoundedCornerShape(if (compact) 14.dp else 0.dp))
            .clickable(enabled = onDoubleTapLike != null) { onDoubleTapLike?.invoke() }
    ) {
        if (post.mediaUrl != null && !post.video) {
            AsyncImage(
                model = post.mediaUrl,
                contentDescription = post.caption,
                contentScale = ContentScale.Crop,
                modifier = Modifier.fillMaxSize()
            )
        }
        Canvas(Modifier.fillMaxSize()) {
            val w = size.width
            val h = size.height
            drawCircle(Color.White.copy(alpha = 0.16f), radius = min(w, h) * 0.27f, center = Offset(w * .82f, h * .18f))
            drawCircle(Color.White.copy(alpha = 0.10f), radius = min(w, h) * 0.16f, center = Offset(w * .18f, h * .25f))
            val hill = Path().apply {
                moveTo(0f, h * .76f)
                quadraticBezierTo(w * .25f, h * .55f, w * .52f, h * .76f)
                quadraticBezierTo(w * .74f, h * .58f, w, h * .72f)
                lineTo(w, h)
                lineTo(0f, h)
                close()
            }
            drawPath(hill, Color(0xFF102A1C).copy(alpha = if (post.mediaUrl == null) .24f else .10f))
            drawLine(Color.White.copy(alpha = .6f), Offset(w * .09f, h * .88f), Offset(w * .91f, h * .88f), 2.dp.toPx(), StrokeCap.Round)
            if (post.video) {
                drawCircle(Color.Black.copy(alpha = .25f), radius = 36.dp.toPx(), center = center)
                drawCircle(Color.White.copy(alpha = .9f), radius = 35.dp.toPx(), center = center, style = Stroke(2.dp.toPx()))
            }
        }
        if (post.video) {
            Icon(
                Icons.Default.PlayArrow,
                contentDescription = "Play video",
                tint = Color.White,
                modifier = Modifier.align(Alignment.Center).size(54.dp)
            )
        }
        Surface(
            color = Color.Black.copy(alpha = .30f),
            shape = RoundedCornerShape(18.dp),
            modifier = Modifier.align(Alignment.TopStart).padding(14.dp)
        ) {
            Text("${post.kind.emoji} ${post.kind.label}", color = Color.White, fontWeight = FontWeight.SemiBold, modifier = Modifier.padding(horizontal = 12.dp, vertical = 8.dp))
        }
        Column(Modifier.align(Alignment.BottomStart).padding(if (compact) 12.dp else 20.dp)) {
            Text(
                post.visualTitle,
                color = Color.White,
                fontSize = if (compact) 16.sp else 26.sp,
                fontWeight = FontWeight.Black,
                letterSpacing = 0.5.sp,
                maxLines = 2,
                overflow = TextOverflow.Ellipsis
            )
            if (!compact) {
                Spacer(Modifier.height(3.dp))
                Text(post.visualSubtitle, color = Color.White.copy(alpha = .9f), fontWeight = FontWeight.Medium)
            }
        }
    }
}

@Composable
fun PostCard(
    post: SocialPost,
    onLike: () -> Unit,
    onComment: () -> Unit,
    onShare: () -> Unit,
    onSave: () -> Unit,
    onFollow: () -> Unit,
    onProfile: () -> Unit,
    onDelete: () -> Unit,
    onReport: () -> Unit
) {
    var menuOpen by remember { mutableStateOf(false) }
    Surface(color = MaterialTheme.colorScheme.surface) {
        Column {
            Row(
                Modifier.fillMaxWidth().padding(horizontal = 14.dp, vertical = 11.dp),
                verticalAlignment = Alignment.CenterVertically
            ) {
                PersonAvatar(post.author, Modifier.clickable(onClick = onProfile), 42, ring = true)
                Column(Modifier.padding(start = 10.dp).weight(1f)) {
                    VerifiedName(post.author, Modifier.clickable(onClick = onProfile))
                    Text(
                        "${post.location} · ${post.time}",
                        style = MaterialTheme.typography.bodySmall,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                        maxLines = 1,
                        overflow = TextOverflow.Ellipsis
                    )
                }
                if (!post.following && !post.mine) {
                    Text(
                        "Follow",
                        color = SocialPurple,
                        fontWeight = FontWeight.Bold,
                        modifier = Modifier.clickable(onClick = onFollow).padding(8.dp)
                    )
                }
                Box {
                    IconButton(onClick = { menuOpen = true }) { Icon(Icons.Default.MoreVert, "Post options") }
                    DropdownMenu(expanded = menuOpen, onDismissRequest = { menuOpen = false }) {
                        if (post.mine) {
                            DropdownMenuItem(text = { Text("Delete post", color = MaterialTheme.colorScheme.error) }, onClick = { menuOpen = false; onDelete() })
                        } else {
                            DropdownMenuItem(text = { Text("Report post") }, onClick = { menuOpen = false; onReport() })
                        }
                    }
                }
            }
            VillageMedia(post, onDoubleTapLike = onLike)
            Row(
                Modifier.fillMaxWidth().padding(horizontal = 6.dp, vertical = 3.dp),
                verticalAlignment = Alignment.CenterVertically
            ) {
                val heartColor by animateColorAsState(if (post.liked) SocialRed else MaterialTheme.colorScheme.onSurface, label = "heart")
                IconButton(onClick = onLike) {
                    Icon(if (post.liked) Icons.Default.Favorite else Icons.Outlined.FavoriteBorder, "Like", tint = heartColor, modifier = Modifier.size(27.dp))
                }
                IconButton(onClick = onComment) { Icon(Icons.Default.MailOutline, "Comment", modifier = Modifier.size(25.dp)) }
                IconButton(onClick = onShare) { Icon(Icons.Default.Send, "Share", modifier = Modifier.size(25.dp)) }
                Spacer(Modifier.weight(1f))
                IconButton(onClick = onSave) {
                    Icon(Icons.Outlined.Star, "Save", tint = if (post.saved) SocialGold else MaterialTheme.colorScheme.onSurface, modifier = Modifier.size(26.dp))
                }
            }
            Column(Modifier.padding(horizontal = 14.dp)) {
                Text("${post.likes} likes", fontWeight = FontWeight.Bold, style = MaterialTheme.typography.bodyMedium)
                Text(
                    post.caption,
                    style = MaterialTheme.typography.bodyMedium,
                    lineHeight = 20.sp,
                    modifier = Modifier.padding(top = 5.dp)
                )
                Text(
                    "View all ${post.comments} comments",
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                    style = MaterialTheme.typography.bodyMedium,
                    modifier = Modifier.clickable(onClick = onComment).padding(vertical = 7.dp)
                )
            }
            Spacer(Modifier.height(10.dp))
            Box(Modifier.fillMaxWidth().height(1.dp).background(MaterialTheme.colorScheme.outlineVariant.copy(alpha = .55f)))
        }
    }
}

@Composable
fun RoundAction(icon: ImageVector, label: String, color: Color, onClick: () -> Unit) {
    Column(
        horizontalAlignment = Alignment.CenterHorizontally,
        modifier = Modifier.clickable(onClick = onClick).padding(horizontal = 5.dp)
    ) {
        Box(
            Modifier.size(54.dp).background(color.copy(alpha = .12f), CircleShape),
            contentAlignment = Alignment.Center
        ) { Icon(icon, label, tint = color, modifier = Modifier.size(25.dp)) }
        Text(label, style = MaterialTheme.typography.labelSmall, fontWeight = FontWeight.SemiBold, modifier = Modifier.padding(top = 5.dp))
    }
}

fun sharePost(context: Context, post: SocialPost) {
    val text = buildString {
        append(post.kind.emoji).append(' ').append(post.caption)
        append("\n\n📍 ").append(post.location)
        append("\n\nShared from Mana Koratlagudem")
    }
    val intent = Intent(Intent.ACTION_SEND).apply {
        type = "text/plain"
        putExtra(Intent.EXTRA_TEXT, text)
    }
    context.startActivity(Intent.createChooser(intent, "Share village post"))
}
