from __future__ import annotations

from django.contrib.admin.views.decorators import staff_member_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib.auth.mixins import UserPassesTestMixin
from django.http import JsonResponse
from django.utils.decorators import method_decorator
from django.views import View
from django.views.generic import ListView

from .models import FursaFriend
from apps.authentication.models import CustomUser as User

# Create your views here.


class StaffRequiredMixin(LoginRequiredMixin, UserPassesTestMixin):
    def test_func(self):
        return self.request.user.is_staff


@method_decorator(staff_member_required, name="dispatch")
class FursaFriendListView(ListView):
    model = FursaFriend
    template_name = "admin/fursa_friend/fursa_friend_list.html"
    context_object_name = "fursa_friends"

    def get_queryset(self):
        return super().get_queryset().select_related("user", "added_by")


@method_decorator(staff_member_required, name="dispatch")
class FursaFriendBulkActionView(View):
    def post(self, request, *args, **kwargs):
        action = request.POST.get("action")
        user_ids = request.POST.getlist("users")

        if not action or not user_ids:
            return JsonResponse({"success": False, "message": "Action and users are required"})

        try:
            if action == "add_to_fursa":
                # Add users to Fursa Friends
                for user_id in user_ids:
                    user = User.objects.get(id=user_id, user_type="volunteer")
                    FursaFriend.objects.get_or_create(user=user, added_by=request.user)
                message = f"Successfully added {len(user_ids)} users to Forsa Friends"

            elif action == "remove_from_fursa":
                # Remove users from Fursa Friends
                FursaFriend.objects.filter(user_id__in=user_ids).delete()
                message = f"Successfully removed {len(user_ids)} users from Forsa Friends"

            else:
                return JsonResponse({"success": False, "message": "Invalid action"})

            return JsonResponse({"success": True, "message": message})

        except Exception as e:
            return JsonResponse({"success": False, "message": str(e)})
