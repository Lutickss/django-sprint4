from django.contrib.auth import get_user_model, login
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from .forms import CommentForm, PostForm, ProfileForm, RegistrationForm
from .models import Category, Comment, Post


User = get_user_model()
PAGE_SIZE = 10


def published_posts():
    return Post.objects.filter(
        pub_date__lte=timezone.now(),
        is_published=True,
        category__is_published=True,
    ).select_related('author', 'category', 'location').annotate(
        comment_count=Count('comments')
    ).order_by('-pub_date')


def paginated_context(request, posts):
    page_obj = Paginator(posts, PAGE_SIZE).get_page(request.GET.get('page'))
    return {'page_obj': page_obj, 'post_list': page_obj.object_list}


def index(request):
    return render(request, 'blog/index.html', paginated_context(
        request, published_posts()
    ))


def post_detail(request, id):
    posts = Post.objects.select_related('author', 'category', 'location')
    public = Q(pub_date__lte=timezone.now(), is_published=True,
               category__is_published=True)
    if request.user.is_authenticated:
        posts = posts.filter(Q(author=request.user) | public)
    else:
        posts = posts.filter(public)
    post = get_object_or_404(posts, pk=id)
    comments = post.comments.select_related('author').all()
    return render(request, 'blog/detail.html', {
        'post': post, 'comments': comments, 'form': CommentForm(),
    })


def category_posts(request, category_slug):
    category = get_object_or_404(Category, slug=category_slug,
                                 is_published=True)
    context = paginated_context(
        request, published_posts().filter(category=category)
    )
    context['category'] = category
    return render(request, 'blog/category.html', context)


def profile(request, username):
    profile_user = get_object_or_404(User, username=username)
    posts = Post.objects.filter(author=profile_user).select_related(
        'author', 'category', 'location'
    ).annotate(comment_count=Count('comments')).order_by('-pub_date')
    if request.user != profile_user:
        posts = posts.filter(
            pub_date__lte=timezone.now(), is_published=True,
            category__is_published=True,
        )
    context = paginated_context(request, posts)
    context['profile'] = profile_user
    return render(request, 'blog/profile.html', context)


@login_required
def edit_profile(request):
    form = ProfileForm(request.POST or None, instance=request.user)
    if form.is_valid():
        form.save()
        return redirect('blog:profile', username=request.user.username)
    return render(request, 'blog/user.html', {'form': form})


def register(request):
    form = RegistrationForm(request.POST or None)
    if form.is_valid():
        user = form.save()
        login(request, user)
        return redirect('blog:profile', username=user.username)
    return render(request, 'registration/registration_form.html', {
        'form': form,
    })


@login_required
def create_post(request):
    form = PostForm(request.POST or None, request.FILES or None)
    if form.is_valid():
        post = form.save(commit=False)
        post.author = request.user
        post.save()
        return redirect('blog:profile', username=request.user.username)
    return render(request, 'blog/create.html', {'form': form})


@login_required
def edit_post(request, post_id):
    post = get_object_or_404(Post, pk=post_id)
    if post.author != request.user:
        return redirect('blog:post_detail', id=post_id)
    form = PostForm(request.POST or None, request.FILES or None, instance=post)
    if form.is_valid():
        form.save()
        return redirect('blog:post_detail', id=post_id)
    return render(request, 'blog/create.html', {'form': form})


@login_required
def delete_post(request, post_id):
    post = get_object_or_404(Post, pk=post_id)
    if post.author != request.user:
        return redirect('blog:post_detail', id=post_id)
    if request.method == 'POST':
        post.delete()
        return redirect('blog:profile', username=request.user.username)
    return render(request, 'blog/create.html', {
        'form': PostForm(instance=post),
    })


@login_required
def add_comment(request, post_id):
    post = get_object_or_404(published_posts(), pk=post_id)
    form = CommentForm(request.POST or None)
    if form.is_valid():
        comment = form.save(commit=False)
        comment.author = request.user
        comment.post = post
        comment.save()
    return redirect('blog:post_detail', id=post_id)


@login_required
def edit_comment(request, post_id, comment_id):
    comment = get_object_or_404(Comment, pk=comment_id, post_id=post_id)
    if comment.author != request.user:
        return redirect('blog:post_detail', id=post_id)
    form = CommentForm(request.POST or None, instance=comment)
    if form.is_valid():
        form.save()
        return redirect('blog:post_detail', id=post_id)
    return render(request, 'blog/comment.html', {
        'comment': comment, 'form': form,
    })


@login_required
def delete_comment(request, post_id, comment_id):
    comment = get_object_or_404(Comment, pk=comment_id, post_id=post_id)
    if comment.author != request.user:
        return redirect('blog:post_detail', id=post_id)
    if request.method == 'POST':
        comment.delete()
        return redirect('blog:post_detail', id=post_id)
    return render(request, 'blog/comment.html', {
        'comment': comment,
    })
