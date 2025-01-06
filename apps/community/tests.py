from __future__ import annotations

from datetime import datetime
from datetime import timedelta

from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient
from rest_framework.test import APITestCase

from .constants import ImpressionType as it
from .models import Impression
from .models import Post
from .models import Reply
from apps.authentication.models import CustomUser as User


class PostAPITests(APITestCase):
    def setUp(self):
        """Set up test data"""
        # Create test user
        self.client = APIClient()
        self.user = User.objects.create_user(
            username="testuser", email="test@example.com", password="testpass123"
        )
        self.client.force_authenticate(user=self.user)

        # Create a test post
        self.post = Post.objects.create(
            user=self.user,
            title="Test Post",
            description="Test Description",
            is_idea=False,
        )

    def test_create_post(self):
        """Test creating a new post"""
        url = reverse("post-list")
        data = {
            "title": "New Test Post",
            "description": "New Test Description",
            "is_idea": True,
            "organizing_support": False,
        }

        response = self.client.post(url, data, format="json")
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(Post.objects.count(), 2)
        self.assertEqual(response.data["title"], "New Test Post")
        self.assertEqual(response.data["is_idea"], True)

    def test_get_post_list(self):
        """Test retrieving list of posts"""
        url = reverse("post-list")
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data["results"]), 1)

    def test_get_post_detail(self):
        """Test retrieving a specific post"""
        url = reverse("post-detail", kwargs={"pk": self.post.pk})
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["title"], "Test Post")

    def test_update_post(self):
        """Test updating an existing post"""
        url = reverse("post-detail", kwargs={"pk": self.post.pk})
        data = {
            "title": "Updated Title",
            "description": "Updated Description",
            "is_idea": True,
        }
        response = self.client.patch(url, data, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["title"], "Updated Title")

    def test_delete_post(self):
        """Test deleting a post"""
        url = reverse("post-detail", kwargs={"pk": self.post.pk})
        response = self.client.delete(url)
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertEqual(Post.objects.count(), 0)

    def test_filter_posts_by_date_range(self):
        """Test filtering posts by date range"""
        # Create posts with different dates
        yesterday = datetime.now() - timedelta(days=1)
        old_post = Post.objects.create(  # noqa
            user=self.user, title="Old Post", created_at=yesterday
        )

        url = reverse("post-list")
        response = self.client.get(
            url,
            {
                "start_date": yesterday.strftime("%Y-%m-%d"),
                "end_date": datetime.now().strftime("%Y-%m-%d"),
            },
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data["results"]), 2)

    def test_filter_posts_by_is_idea(self):
        """Test filtering posts by is_idea field"""
        # Create an idea post
        Post.objects.create(user=self.user, title="Idea Post", is_idea=True)

        url = reverse("post-list")
        response = self.client.get(url, {"is_idea": "true"})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data["results"]), 1)
        self.assertTrue(response.data["results"][0]["is_idea"])

    def test_order_by_impressions(self):
        """Test ordering posts by impression count"""
        # Create another post with more impressions
        post2 = Post.objects.create(user=self.user, title="Popular Post")

        # Create impressions for post2
        Impression.objects.create(
            post=post2, user=self.user, impression_type="like", is_active=True
        )
        Impression.objects.create(
            post=post2, user=self.user, impression_type="applaud", is_active=True
        )

        url = reverse("post-list")
        response = self.client.get(url, {"order_by_impressions": "true"})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["results"][0]["id"], post2.id)

    def test_invalid_date_format(self):
        """Test invalid date format handling"""
        url = reverse("post-list")
        response = self.client.get(url, {"start_date": "invalid-date"})
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_unauthorized_access(self):
        """Test unauthorized access to create post"""
        # Create a new client without authentication
        unauthorized_client = APIClient()
        url = reverse("post-list")
        data = {"title": "Unauthorized Post", "description": "This should fail"}
        response = unauthorized_client.post(url, data, format="json")
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_pagination(self):
        """Test pagination of posts"""
        # Create 15 additional posts
        for i in range(15):
            Post.objects.create(
                user=self.user,
                title=f"Pagination Test Post {i}",
                description=f"Description {i}",
            )

        url = reverse("post-list")
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)

        # Check pagination structure
        self.assertIn("count", response.data)
        self.assertIn("page_size", response.data)
        self.assertIn("page_number", response.data)
        self.assertIn("page_count", response.data)
        self.assertIn("results", response.data)

        # Check pagination values
        self.assertEqual(response.data["count"], 16)  # 15 new posts + 1 from setUp
        self.assertEqual(response.data["page_size"], 10)
        self.assertEqual(response.data["page_number"], 1)
        self.assertEqual(len(response.data["results"]), 10)  # First page should have 10 items

        # Test second page
        response = self.client.get(url + "?page=2")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            len(response.data["results"]), 6
        )  # Second page should have remaining 6 items
        self.assertEqual(response.data["page_number"], 2)


class ReplyAPITests(APITestCase):
    def setUp(self):
        """Set up test data"""
        # Create test user
        self.client = APIClient()
        self.user = User.objects.create_user(
            username="testuser", email="test@example.com", password="testpass123"
        )
        self.client.force_authenticate(user=self.user)

        # Create another user for testing
        self.another_user = User.objects.create_user(
            username="anotheruser", email="another@example.com", password="testpass123"
        )

        # Create a test post
        self.post = Post.objects.create(
            user=self.user, title="Test Post", description="Test Description"
        )

        # Create a test reply
        self.reply = Reply.objects.create(
            post=self.post, user=self.user, content="Test Reply Content"
        )

    def test_create_reply(self):
        """Test creating a new reply to a post"""
        url = reverse("reply-list")
        data = {
            "post": self.post.id,
            "content": "New Reply Content",
            "user": self.user.id,
        }

        response = self.client.post(url, data, format="json")
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(Reply.objects.count(), 2)
        self.assertEqual(response.data["content"], "New Reply Content")
        self.assertEqual(response.data["post"]["id"], self.post.id)
        self.assertEqual(response.data["user"]["id"], self.user.id)

    def test_create_nested_reply(self):
        """Test creating a reply to another reply"""
        url = reverse("reply-list")
        data = {
            "post": self.post.id,
            "reply_to": self.reply.id,
            "content": "Nested Reply Content",
        }

        response = self.client.post(url, data, format="json")
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["reply_to"]["id"], self.reply.id)
        self.assertEqual(response.data["content"], "Nested Reply Content")

    def test_get_reply_list(self):
        """Test retrieving list of replies"""
        url = reverse("reply-list")
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data["results"]), 1)

    def test_get_reply_detail(self):
        """Test retrieving a specific reply"""
        url = reverse("reply-detail", kwargs={"pk": self.reply.pk})
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["content"], "Test Reply Content")

    def test_update_reply(self):
        """Test updating an existing reply"""
        url = reverse("reply-detail", kwargs={"pk": self.reply.pk})
        data = {"content": "Updated Reply Content"}
        response = self.client.patch(url, data, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["content"], "Updated Reply Content")

    def test_delete_reply(self):
        """Test deleting a reply"""
        url = reverse("reply-detail", kwargs={"pk": self.reply.pk})
        response = self.client.delete(url)
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertEqual(Reply.objects.count(), 0)

    def test_get_post_replies(self):
        """Test getting all replies for a specific post"""
        # Create additional replies for the post
        Reply.objects.create(post=self.post, user=self.another_user, content="Another Reply")
        Reply.objects.create(post=self.post, user=self.user, content="Third Reply")

        url = reverse("reply-get-post-replies", kwargs={"post_id": self.post.id})
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data["results"]), 3)  # Should return all 3 replies

    def test_reply_count(self):
        """Test reply count functionality"""
        # Create a nested reply
        nested_reply = Reply.objects.create(  # noqa
            post=self.post,
            user=self.another_user,
            reply_to=self.reply,
            content="Nested Reply",
        )

        url = reverse("reply-detail", kwargs={"pk": self.reply.pk})
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["reply_count"], 1)  # One nested reply
        self.assertEqual(response.data["post_reply_count"], 2)  # Total replies to post

    def test_nested_replies_structure(self):
        """Test the structure of nested replies"""
        # Create multiple levels of nested replies
        first_nested = Reply.objects.create(
            post=self.post,
            user=self.another_user,
            reply_to=self.reply,
            content="First Nested Reply",
        )

        second_nested = Reply.objects.create(  # noqa
            post=self.post,
            user=self.user,
            reply_to=first_nested,
            content="Second Nested Reply",
        )

        url = reverse("reply-detail", kwargs={"pk": self.reply.pk})
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)

        # Check nested replies structure
        self.assertTrue("replies_to" in response.data)
        self.assertEqual(len(response.data["replies_to"]), 1)
        self.assertEqual(response.data["replies_to"][0]["content"], "First Nested Reply")
        self.assertEqual(len(response.data["replies_to"][0]["replies_to"]), 1)

    def test_unauthorized_reply(self):
        """Test creating reply without authentication"""
        self.client.force_authenticate(user=None)
        url = reverse("reply-list")
        data = {"post": self.post.id, "content": "Unauthorized Reply"}
        response = self.client.post(url, data, format="json")
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_pagination_of_post_replies(self):
        """Test pagination of replies for a specific post"""
        # Create 15 additional replies
        for i in range(15):
            Reply.objects.create(post=self.post, user=self.user, content=f"Reply {i}")

        url = reverse("reply-get-post-replies", kwargs={"post_id": self.post.id})
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)

        # Check pagination structure
        self.assertIn("count", response.data)
        self.assertIn("page_size", response.data)
        self.assertIn("page_number", response.data)
        self.assertIn("page_count", response.data)
        self.assertIn("results", response.data)

        # Verify first page
        self.assertEqual(response.data["count"], 16)  # 15 new replies + 1 original
        self.assertEqual(response.data["page_size"], 10)
        self.assertEqual(response.data["page_number"], 1)
        self.assertEqual(len(response.data["results"]), 10)

        # Test second page
        response = self.client.get(url + "?page=2")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data["results"]), 6)
        self.assertEqual(response.data["page_number"], 2)


class ImpressionViewSetTestCase(APITestCase):
    def setUp(self):
        """Set up test data"""
        self.client = APIClient()
        self.user = User.objects.create_user(
            username="testuser", email="test@example.com", password="testpass123"
        )
        self.client.force_authenticate(user=self.user)

        self.another_user = User.objects.create_user(
            username="anotheruser", email="another@example.com", password="testpass123"
        )

        self.post = Post.objects.create(
            user=self.user, title="Test Post", description="Test description"
        )
        self.reply = Reply.objects.create(post=self.post, user=self.user, content="Test reply")
        self.impression = Impression.objects.create(
            post=self.post, user=self.user, impression_type=it.LIKE, is_active=True
        )

    def test_list_post_impressions(self):
        """Test retrieving all post impressions"""
        response = self.client.get("/api/impressions/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("results", response.data)

    def test_filter_by_post(self):
        """Test filtering impressions by post ID"""
        response = self.client.get(f"/api/impressions/?post={self.post.id}")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data["results"]), 1)
        self.assertEqual(response.data["results"][0]["post"]["id"], self.post.id)

    def test_filter_by_reply(self):
        """Test filtering impressions by reply ID"""
        Impression.objects.create(
            post=self.post,
            reply=self.reply,
            user=self.user,
            impression_type=it.LIKE,
            is_active=True,
        )
        response = self.client.get(f"/api/impressions/?reply={self.reply.id}")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data["results"]), 1)
        self.assertEqual(response.data["results"][0]["reply"]["id"], self.reply.id)

    def test_filter_by_user(self):
        """Test filtering impressions by user ID"""
        response = self.client.get(f"/api/impressions/?user={self.user.id}")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertGreaterEqual(len(response.data["results"]), 1)
        self.assertEqual(response.data["results"][0]["user"]["id"], self.user.id)

    def test_create_post_impression(self):
        """Test creating a new post impression"""
        payload = {
            "post": self.post.id,
            "impression_type": it.APPLAUD,
            "is_active": True,
        }
        response = self.client.post("/api/impressions/", payload)
        print("response: ", response.data)
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(Impression.objects.count(), 2)

    def test_get_post_impressions_action(self):
        """Test retrieving impressions for a specific post"""
        response = self.client.get(f"/api/impressions/post/{self.post.id}/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data["results"]), 1)

    def test_get_reply_impressions_action(self):
        """Test retrieving impressions for a specific reply"""
        Impression.objects.create(
            post=self.post,
            reply=self.reply,
            user=self.user,
            impression_type=it.LIKE,
            is_active=True,
        )
        response = self.client.get(f"/api/impressions/reply/{self.reply.id}/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data["results"]), 1)

    def test_unauthenticated_access(self):
        """Test that unauthenticated users cannot access the API"""
        self.client.logout()
        response = self.client.get("/api/impressions/")
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
