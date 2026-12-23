"""HTTP adapters for preferences; permissions and serializers retain API contracts."""
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from django.db import transaction
from apps.users.models import CustomUser
from apps.users.models import UserPreference
from apps.users.serializers import UserPreferenceSerializer
from apps.users.permissions import IsCommonParticipant


class UserPreferenceView(APIView):
    permission_classes = [IsAuthenticated, IsCommonParticipant]

    def get(self, request):
        preferences = UserPreference.objects.filter(user=request.user).first()
        data = UserPreferenceSerializer(preferences or UserPreference(user=request.user)).data
        data['cadastradas'] = preferences is not None
        return Response(data)

    @transaction.atomic
    def patch(self, request):
        # Locking the owner serializes initial creation and overlapping partial updates.
        CustomUser.objects.select_for_update().get(pk=request.user.pk)
        preferences, _created = UserPreference.objects.get_or_create(user=request.user)
        serializer = UserPreferenceSerializer(
            preferences,
            data=request.data,
            partial=True,
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response({**serializer.data, 'cadastradas': True})

    @transaction.atomic
    def delete(self, request):
        UserPreference.objects.filter(user=request.user).delete()
        return Response(status=status.HTTP_204_NO_CONTENT)
