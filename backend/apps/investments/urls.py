from rest_framework.routers import DefaultRouter

from .views import InvestmentCategoryViewSet, InvestmentViewSet

router = DefaultRouter()
router.register('categories', InvestmentCategoryViewSet)
router.register('', InvestmentViewSet)

urlpatterns = router.urls
