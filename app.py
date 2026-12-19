"""Streamlit host for the supplied HTML prototype and recipe services."""
from __future__ import annotations

import base64
import json
import logging
import os
import shutil
import tempfile
import time
from pathlib import Path

import streamlit as st
import streamlit.components.v1 as components


BASE_DIR = Path(__file__).resolve().parent
HTML_PATH = BASE_DIR / "frontend" / "app_source.html"
HERO_MASCOT_PATH = BASE_DIR / "frontend" / "assets" / "mascot_smile.png"
LEFT_MASCOT_PATH = BASE_DIR / "frontend" / "assets" / "mascot_thinking.png"
RECIPE_THUMBNAIL_CACHE = BASE_DIR / "data" / "processed" / "recipe_thumbnails"
RECIPE_THUMBNAIL_MANIFEST = RECIPE_THUMBNAIL_CACHE / "manifest.json"
LEGACY_THUMBNAIL_DIR = BASE_DIR / "frontend" / "assets" / "recipe_thumbnails"
LEGACY_THUMBNAILS = {"3238": "3238.webp", "3227": "3227.webp"}
COMPONENT_DIR = Path(tempfile.gettempdir()) / "what_to_eat_recipe_component"
SHOW_PERFORMANCE_TOOLS = (
    os.getenv("SHOW_PERFORMANCE_TOOLS", "").strip().lower()
    in {"1", "true", "yes", "on"}
    and not os.getenv("WEBSITE_SITE_NAME")
)


def _prepare_recipe_thumbnails() -> dict[str, str]:
    sources: dict[str, tuple[Path, str]] = {}
    if RECIPE_THUMBNAIL_MANIFEST.is_file():
        try:
            manifest = json.loads(RECIPE_THUMBNAIL_MANIFEST.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            manifest = {}
        if isinstance(manifest, dict):
            for recipe_id, filename in manifest.items():
                safe_name = Path(str(filename)).name
                source = RECIPE_THUMBNAIL_CACHE / safe_name
                if source.is_file():
                    sources[str(recipe_id)] = (source, safe_name)

    for recipe_id, filename in LEGACY_THUMBNAILS.items():
        if recipe_id not in sources:
            source = LEGACY_THUMBNAIL_DIR / filename
            if source.is_file():
                sources[recipe_id] = (source, filename)

    if not sources:
        return {}

    component_thumbnail_dir = COMPONENT_DIR / "recipe-thumbnails"
    component_thumbnail_dir.mkdir(parents=True, exist_ok=True)
    recipe_map = {}
    for recipe_id, (source, filename) in sources.items():
        target = component_thumbnail_dir / filename
        if (
            not target.is_file()
            or target.stat().st_size != source.stat().st_size
            or target.stat().st_mtime_ns < source.stat().st_mtime_ns
        ):
            shutil.copyfile(source, target)
        recipe_map[recipe_id] = f"./recipe-thumbnails/{filename}"
    return recipe_map


def _bridge_script() -> str:
    """Add the Streamlit component protocol to the prototype's existing page."""
    return r"""<script>
(() => {
  try {
    window.parent.document.documentElement.lang = 'ko';
    window.parent.document.title = '뭐해먹고살지?';
  } catch (_) {}
  let nonceCounter = 0;
  let lastReplyNonce = null;
  let selectedSeasonings = [];
  let assumeBasicPantry = true;
  const makeBrowserId = () => {
    if (window.crypto?.randomUUID) return window.crypto.randomUUID();
    return 'xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx'.replace(/[xy]/g, ch => {
      const value = Math.random() * 16 | 0;
      return (ch === 'x' ? value : (value & 3 | 8)).toString(16);
    });
  };
  let browserClientId;
  try {
    browserClientId = localStorage.getItem('what-to-eat-browser-id-v1');
    if (!/^[0-9a-f-]{36}$/i.test(browserClientId || '')) {
      browserClientId = makeBrowserId();
      localStorage.setItem('what-to-eat-browser-id-v1', browserClientId);
    }
  } catch (_) {
    browserClientId = makeBrowserId();
  }
  let favoriteIds = new Set();
  let sampleRecipes = null;
  let topFavorites = null;
  let topFavoritesDate = null;
  const send = (type, data = {}) => window.parent.postMessage(
    {isStreamlitMessage:true, type, ...data}, '*'
  );
  const updateComponentFrameHeight = () => {
    const isMobile = window.matchMedia('(max-width: 730px)').matches;
    const viewportHeight = window.parent?.innerHeight || window.innerHeight;
    send('streamlit:setFrameHeight', {
      height:Math.ceil(isMobile ? viewportHeight : Math.max(0, viewportHeight - 16))
    });
  };
  const scheduleComponentFrameHeight = () => requestAnimationFrame(updateComponentFrameHeight);
  const escapeHtml = value => String(value ?? '').replace(/[&<>\"']/g, ch => ({
    '&':'&amp;', '<':'&lt;', '>':'&gt;', '\"':'&quot;', "'":'&#39;'
  }[ch]));
  const request = (kind, extra = {}) => {
    nonceCounter += 1;
    send('streamlit:setComponentValue', {
      dataType:'json',
      value:{nonce:`${Date.now()}-${nonceCounter}`, kind, client_id:browserClientId,
        ingredients:Array.isArray(items) ? [...items] : [],
        seasonings:[...selectedSeasonings],
        assume_basic_pantry:assumeBasicPantry,
        sort_by:document.getElementById('recommend-sort')?.value || 'match',
        category:typeof category === 'string' ? category : '전체',
        ...extra}
    });
  };
  const showMessage = (target, message, color = '') => {
    const el = document.getElementById(target);
    if (el) el.innerHTML = `<div class="empty" style="${color}">${escapeHtml(message)}</div>`;
  };
  document.querySelector('#recommend-page .section-note')?.remove();
  const ingredientField = document.getElementById('ingredient');
  if (ingredientField) {
    ingredientField.placeholder = '가지고 있는 재료를 하나씩 추가해 주세요 (예: 양파)';
  }
  const renderDetailBody = detail => {
    if (!detail) return '<div>상세 정보를 찾을 수 없습니다.</div>';
    const ingredients = Array.isArray(detail.ingredients) ? detail.ingredients : [];
    let steps = detail.instructions || [];
    if (typeof steps === 'string') {
      try { steps = JSON.parse(steps); } catch (_) { steps = [steps]; }
    }
    if (!Array.isArray(steps)) steps = [steps];
    const ingredientHtml = ingredients.length
      ? ingredients.map(item => {
          const name = item.original_name || item.canonical_name || '';
          const amount = item.amount ? ` · ${escapeHtml(item.amount)}` : '';
          const section = item.section ? ` <span class="meta">(${escapeHtml(item.section)})</span>` : '';
          return `${escapeHtml(name)}${amount}${section}`;
        }).join('<br>')
      : '<span class="meta">등록된 재료 정보가 없습니다.</span>';
    const nutritionFields = [
      ['열량', detail.calories_kcal, 'kcal'],
      ['탄수화물', detail.carbohydrates_g, 'g'],
      ['단백질', detail.protein_g, 'g'],
      ['지방', detail.fat_g, 'g'],
      ['나트륨', detail.sodium_mg, 'mg'],
    ];
    const nutritionItems = nutritionFields
      .filter(([, value]) => value !== null && value !== undefined && value !== '' && Number.isFinite(Number(value)))
      .map(([label, value, unit]) => `<div class="nutrition-item"><span>${label}</span><strong>${Number(value).toLocaleString('ko-KR')} ${unit}</strong></div>`)
      .join('');
    const nutritionHtml = nutritionItems
      ? `<section class="nutrition-panel"><strong>영양 정보</strong><div class="nutrition-grid">${nutritionItems}</div><small>${detail.nutrition_basis ? `기준량: ${escapeHtml(detail.nutrition_basis)}` : '원본 데이터에 기준량 정보가 없어 제공값을 그대로 표시합니다.'}</small></section>`
      : '';
    const stepsHtml = steps.map((step, index) => {
      const stepNumber = Number.isInteger(Number(step?.step)) && Number(step.step) > 0
        ? Number(step.step)
        : index + 1;
      let text = typeof step === 'string'
        ? step
        : (step?.text || step?.description || step?.instruction || '');
      text = String(text ?? '').trim().replace(/^\s*\d+\s*[.)、:：-](?:\s+|$)/, '');
      if (/^\d+$/.test(text) && Number(text) === stepNumber) text = '';
      return text
        ? `<div class="recipe-step"><span class="recipe-step-number">${stepNumber}.</span><span>${escapeHtml(text)}</span></div>`
        : `<div class="recipe-step"><span class="recipe-step-number">${stepNumber}.</span><span></span></div>`;
    }).join('') || '<div class="meta">등록된 조리 순서가 없습니다.</div>';
    return `<strong>필요 재료</strong><div>${ingredientHtml}</div>
      <strong style="display:block;margin-top:12px">조리 순서</strong>${stepsHtml}${nutritionHtml}`;
  };
  const renderDetail = (detail, showPhoto = false) => {
    if (!detail) return renderDetailBody(detail);
    if (!showPhoto) return renderDetailBody(detail);
    const recipeId = String(detail.recipe_id ?? '');
    const imageSource = window.recipeThumbnails?.[recipeId] || detail.image_url || '';
    const hasImage = /^(https?:\/\/|\.\/recipe-thumbnails\/)/i.test(imageSource)
      && !/^https?:\/\/www\.foodsafetykorea\.go\.kr\/?$/i.test(imageSource);
    const imageHtml = hasImage
      ? `<div class="detail-recipe-photo"><img src="${escapeHtml(imageSource)}" alt="${escapeHtml(detail.recipe_name || '')}" loading="eager" decoding="async"></div>`
      : '';
    return imageHtml + renderDetailBody(detail);
  };
  const renderCard = (recipe, kind, categoryLabel) => {
    const id = String(recipe.recipe_id ?? '');
    const name = recipe.recipe_name || recipe.name || '이름 없음';
    const type = recipe.category || recipe.type || categoryLabel || '';
    const search = kind === 'search' || kind === 'browse' || kind === 'favorite';
    const rate = Math.max(0, Math.min(100, Number(recipe.match_rate ?? recipe.score ?? 0)));
    const matched = recipe.matched_ingredients || recipe.have || [];
    const related = recipe.related_ingredients || [];
    const missing = recipe.missing_ingredients || recipe.missing || [];
    const imageSource = window.recipeThumbnails?.[id] || recipe.image_url || '';
    const hasImage = /^(https?:\/\/|\.\/recipe-thumbnails\/)/i.test(imageSource)
      && !/^https?:\/\/www\.foodsafetykorea\.go\.kr\/?$/i.test(imageSource);
    const imageUrl = hasImage
      ? `<div class="recipe-photo">
          <img class="photo-backdrop" src="${escapeHtml(imageSource)}" alt="" aria-hidden="true" loading="lazy" decoding="async">
          <img class="photo-main" src="${escapeHtml(imageSource)}" alt="${escapeHtml(name)}" loading="lazy" decoding="async">
        </div>`
      : '';
    const scoreHtml = search ? '' : `<span class="percent">${rate.toFixed(1).replace(/\.0$/, '')}%</span>`;
    const progressHtml = search ? '' : `<div class="progress"><i style="width:${rate}%"></i></div>`;
    const isFavorite = favoriteIds.has(id);
    const ingredientHtml = search ? '' : `
      <p class="subline"><b>보유</b> ${matched.length ? matched.map(escapeHtml).join(', ') : '없음'}</p>
      ${related.length ? `<p class="subline"><b>유사</b> ${related.map(escapeHtml).join(', ')}</p>` : ''}
      <p class="subline"><b>부족</b> ${missing.length ? missing.map(escapeHtml).join(', ') : '없음'}</p>`;
    const method = recipe.cooking_method ? ` · ${escapeHtml(recipe.cooking_method)}` : '';
    const favoriteButton = `<button class="favorite-toggle${isFavorite ? ' is-favorite' : ''}" type="button" data-favorite-recipe-id="${escapeHtml(id)}" aria-pressed="${isFavorite}">${isFavorite ? '\u2665 \uc990\uaca8\ucc3e\uae30 \ud574\uc81c' : '\u2661 \uc990\uaca8\ucc3e\uae30'}</button>`;
    const detailsButton = `<button class="details" type="button" data-recipe-id="${escapeHtml(id)}">재료와 조리 순서 보기 +</button>`;
    const actionHtml = kind === 'favorite'
      ? `<div class="recipe-card-actions">${favoriteButton}${detailsButton}</div>`
      : `${favoriteButton}${detailsButton}`;
    return `<article class="result">
      <div class="result-top"><div><h3>${escapeHtml(name)}</h3><div class="meta">${escapeHtml(type)}${method}</div></div>${scoreHtml}</div>
      ${progressHtml}${ingredientHtml}${imageUrl}
      ${actionHtml}
      <div class="details-content" data-recipe-id="${escapeHtml(id)}"></div>
    </article>`;
  };
  const renderList = reply => {
    const isBrowse = reply.kind === 'browse';
    const isSearch = reply.kind === 'search' || isBrowse;
    const targetId = isSearch ? 'search-results' : 'results';
    const target = document.getElementById(targetId);
    if (!target) return;
    if (reply.error) {
      showMessage(targetId, reply.error, 'color:#b33131');
      return;
    }
    const recipes = Array.isArray(reply.recipes) ? reply.recipes : [];
    const title = isSearch ? '검색 결과' : '추천 레시피';
    target.innerHTML = `<div class="results-head"><strong>${title}</strong><span>총 ${recipes.length}개</span></div>`
      + (recipes.length
        ? recipes.map(recipe => renderCard(recipe, reply.kind, reply.categoryLabel)).join('')
        : '<div class="empty">조건에 맞는 레시피가 없습니다.</div>');
  };

  const renderBrowseList = reply => {
    renderList(reply);
    if (reply.error) return;
    const target = document.getElementById('search-results');
    if (!target) return;
    const title = target.querySelector('.results-head strong');
    const count = target.querySelector('.results-head span');
    if (title) title.textContent = '전체 레시피';
    if (count) count.textContent = `${Number(reply.total || 0).toLocaleString()}개 · ${reply.page}/${reply.total_pages}페이지`;
    target.insertAdjacentHTML('beforeend', `<div class="recipe-pages">
      <button type="button" data-browse-page="${reply.page - 1}" ${reply.page <= 1 ? 'disabled' : ''}>이전</button>
      <span>${reply.page} / ${reply.total_pages}</span>
      <button type="button" data-browse-page="${reply.page + 1}" ${reply.page >= reply.total_pages ? 'disabled' : ''}>다음</button>
    </div>`);
  };

  const ingredientChips = document.getElementById('ingredients');
  const dashboardScroll = document.querySelector('.phone');
  document.addEventListener('wheel', event => {
    if (event.deltaY === 0) return;
    const openRecipeModal = document.querySelector('.hero-recipe-modal:not([hidden])');
    if (openRecipeModal) {
      const modalContent = openRecipeModal.querySelector('.hero-recipe-modal-content');
      event.preventDefault();
      event.stopPropagation();
      if (modalContent) {
        const multiplier = event.deltaMode === 1 ? 16
          : event.deltaMode === 2 ? window.innerHeight : 1;
        modalContent.scrollBy({top:event.deltaY * multiplier, behavior:'auto'});
      }
      return;
    }
    if (!dashboardScroll || dashboardScroll.contains(event.target)) return;
    event.preventDefault();
    const multiplier = event.deltaMode === 1 ? 16
      : event.deltaMode === 2 ? window.innerHeight : 1;
    dashboardScroll.scrollBy({top:event.deltaY * multiplier, behavior:'auto'});
  }, {capture:true, passive:false});
  const myFavoritesSection = document.createElement('section');
  myFavoritesSection.className = 'my-favorites';
  myFavoritesSection.id = 'my-favorites';
  const favoritesPage = document.createElement('section');
  favoritesPage.className = 'favorites-page hidden';
  favoritesPage.id = 'favorites-page';
  const favoritesHeading = document.createElement('h2');
  favoritesHeading.className = 'section-label';
  favoritesHeading.textContent = '즐겨찾기';
  favoritesPage.append(favoritesHeading, myFavoritesSection);
  const hero = document.querySelector('.hero');
  let heroSlideIndex = 0;
  let heroFavoriteContent = null;
  let heroSlideCounter = null;
  const currentHeroRecipes = () => {
    const ranked = Array.isArray(topFavorites) ? topFavorites.slice(0, 5) : [];
    const recipes = ranked.map(recipe => ({...recipe, is_daily_rank: true}));
    const seen = new Set(recipes.map(recipe => String(recipe.recipe_id ?? '')));
    const samples = Array.isArray(sampleRecipes) ? sampleRecipes : [];
    for (const recipe of samples) {
      if (recipes.length >= 5) break;
      const id = String(recipe.recipe_id ?? '');
      if (!id || seen.has(id)) continue;
      recipes.push({...recipe, is_daily_rank: false});
      seen.add(id);
    }
    return recipes;
  };
  const renderHeroCarousel = (animate = false, direction = 1) => {
    if (!hero || !heroFavoriteContent || !heroSlideCounter) return;
    const carouselRecipes = currentHeroRecipes();
    if (!Array.isArray(carouselRecipes)) {
      heroFavoriteContent.textContent = 'Loading sample recipes...';
      return;
    }
    const slideCount = 1 + carouselRecipes.length;
    if (heroSlideIndex >= slideCount) heroSlideIndex = 0;
    heroSlideCounter.textContent = `${heroSlideIndex + 1}/${slideCount}`;
    hero.classList.toggle('hero-show-favorite', heroSlideIndex > 0);
    hero.classList.toggle('hero-promo-test', heroSlideIndex > 0);
    if (heroSlideIndex === 0) return;
    const recipe = carouselRecipes[heroSlideIndex - 1];
    if (!recipe) {
      heroFavoriteContent.innerHTML = '<div class="hero-favorite-loading">\uC778\uAE30 \uB808\uC2DC\uD53C\uAC00 \uC5C6\uC5B4\uC694.</div>';
      return;
    }
    const id = String(recipe.recipe_id ?? '');
    const isFavorite = favoriteIds.has(id);
    const imageSource = window.recipeThumbnails?.[id] || recipe.image_url || '';
    const hasImage = /^(https?:\/\/|\.\/recipe-thumbnails\/)/i.test(imageSource);
    const image = hasImage
      ? `<img src="${escapeHtml(imageSource)}" alt="${escapeHtml(recipe.recipe_name)}" loading="eager" fetchpriority="high" decoding="async">`
      : '<div class="hero-favorite-image-empty">\uC774\uBBF8\uC9C0 \uC900\uBE44 \uC911</div>';
    heroFavoriteContent.innerHTML = `<div class="hero-favorite-picture">${image}</div>
      <div class="hero-promo-shade"></div>
      <button class="hero-promo-hit-area" type="button" data-open-hero-recipe="${escapeHtml(id)}"
        aria-label="${escapeHtml(recipe.recipe_name)} \uC0C1\uC138 \uBCF4\uAE30"></button>
      <button class="hero-favorite-heart favorite-toggle${isFavorite ? ' is-favorite' : ''}" type="button"
        data-favorite-recipe-id="${escapeHtml(id)}" aria-pressed="${isFavorite}"
        aria-label="${isFavorite ? '\uC990\uACA8\uCC3E\uAE30 \uD574\uC81C' : '\uC990\uACA8\uCC3E\uAE30'}"
        title="${isFavorite ? '\uC990\uACA8\uCC3E\uAE30 \uD574\uC81C' : '\uC990\uACA8\uCC3E\uAE30'}">${isFavorite ? '\u2665' : '\u2661'}</button>
      <div class="hero-favorite-copy hero-promo-copy">
        <div class="hero-promo-badges"><span>\uC624\uB298\uC758 \uCD94\uCC9C</span><span>${escapeHtml(recipe.category || '\uC778\uAE30 \uB808\uC2DC\uD53C')}</span></div>
        <h2>${escapeHtml(recipe.recipe_name)}</h2>
      </div>`;
    heroFavoriteContent.classList.remove('hero-slide-from-right', 'hero-slide-from-left');
    if (animate) {
      void heroFavoriteContent.offsetWidth;
      heroFavoriteContent.classList.add(direction > 0 ? 'hero-slide-from-right' : 'hero-slide-from-left');
    }
  };
  let heroAutoplayTimer = null;
  const resetHeroAutoplayTimer = () => {
    clearTimeout(heroAutoplayTimer);
    heroAutoplayTimer = window.setTimeout(() => {
      const recipes = currentHeroRecipes();
      if (Array.isArray(recipes)) {
        heroSlideIndex = (heroSlideIndex + 1) % (recipes.length + 1);
        renderHeroCarousel(true, 1);
      }
      resetHeroAutoplayTimer();
    }, 5000);
  };
  if (hero) {
    heroFavoriteContent = document.createElement('div');
    heroFavoriteContent.className = 'hero-favorite-content';
    hero.appendChild(heroFavoriteContent);
    const controls = document.createElement('div');
    controls.className = 'hero-carousel-controls';
    controls.innerHTML = '<button type="button" class="hero-carousel-prev" aria-label="\uC774\uC804 \uBC30\uB108">&#x2039;</button><span class="hero-carousel-counter">1/6</span><button type="button" class="hero-carousel-next" aria-label="\uB2E4\uC74C \uBC30\uB108">&#x203A;</button>';
    hero.appendChild(controls);
    heroSlideCounter = controls.querySelector('.hero-carousel-counter');
    controls.querySelector('.hero-carousel-prev').addEventListener('click', () => {
      const recipes = currentHeroRecipes();
      const slideCount = (Array.isArray(recipes) ? recipes.length : 5) + 1;
      heroSlideIndex = (heroSlideIndex + slideCount - 1) % slideCount;
      renderHeroCarousel(true, -1);
      resetHeroAutoplayTimer();
    });
    controls.querySelector('.hero-carousel-next').addEventListener('click', () => {
      const recipes = currentHeroRecipes();
      const slideCount = (Array.isArray(recipes) ? recipes.length : 5) + 1;
      heroSlideIndex = (heroSlideIndex + 1) % slideCount;
      renderHeroCarousel(true, 1);
      resetHeroAutoplayTimer();
    });
    resetHeroAutoplayTimer();
  }
  const heroRecipeModal = document.createElement('div');
  heroRecipeModal.className = 'hero-recipe-modal';
  heroRecipeModal.hidden = true;
  heroRecipeModal.innerHTML = `<div class="hero-recipe-dialog" role="dialog" aria-modal="true" aria-labelledby="hero-recipe-title">
    <div class="hero-recipe-modal-header"><h2 id="hero-recipe-title"></h2>
      <button type="button" data-close-hero-recipe aria-label="\uB2EB\uAE30">&times;</button></div>
    <div class="hero-recipe-modal-content"></div>
  </div>`;
  document.body.appendChild(heroRecipeModal);
  const heroRecipeModalContent = heroRecipeModal.querySelector('.hero-recipe-modal-content');
  let heroRecipeDetailKey = null;
  const closeHeroRecipeModal = () => {
    heroRecipeModal.hidden = true;
    heroRecipeDetailKey = null;
  };
  const openHeroRecipeModal = (recipeId, recipeName) => {
    heroRecipeModal.querySelector('#hero-recipe-title').textContent = recipeName || '\uB808\uC2DC\uD53C';
    heroRecipeModalContent.textContent = '\uC0C1\uC138 \uC815\uBCF4\uB97C \uBD88\uB7EC\uC624\uB294 \uC911...';
    heroRecipeModal.hidden = false;
    heroRecipeDetailKey = `hero-${Date.now()}-${Math.random().toString(36).slice(2)}`;
    request('detail', {recipe_id:recipeId, detail_key:heroRecipeDetailKey});
    heroRecipeModal.querySelector('[data-close-hero-recipe]')?.focus();
  };
  heroRecipeModal.addEventListener('click', event => {
    if (event.target === heroRecipeModal || event.target.closest('[data-close-hero-recipe]')) {
      closeHeroRecipeModal();
    }
  });
  document.addEventListener('keydown', event => {
    if (event.key === 'Escape' && !heroRecipeModal.hidden) closeHeroRecipeModal();
  });
  const footerNav = document.querySelector('.bottom');
  const oldSearchNav = document.getElementById('nav-search');
  const oldPantryNav = document.getElementById('nav-pantry');
  if (oldSearchNav) oldSearchNav.hidden = true;
  if (oldPantryNav) oldPantryNav.hidden = true;
  const favoritesNav = document.createElement('button');
  favoritesNav.type = 'button';
  favoritesNav.id = 'nav-favorites';
  favoritesNav.className = 'navbtn';
  favoritesNav.setAttribute('aria-controls', 'my-favorites');
  favoritesNav.innerHTML = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M20.8 4.6a5.5 5.5 0 0 0-7.8 0L12 5.7l-1.1-1.1a5.5 5.5 0 0 0-7.8 7.8l1.1 1.1L12 21l7.8-7.5 1.1-1.1a5.5 5.5 0 0 0-.1-7.8Z"/></svg><span>즐겨찾기</span>';
  if (footerNav) footerNav.appendChild(favoritesNav);
  const searchPage = document.getElementById('search-page');
  if (searchPage?.parentElement) searchPage.insertAdjacentElement('afterend', favoritesPage);
  let favoriteRecipes = [];
  const renderMyFavorites = () => {
    const recipes = Array.isArray(favoriteRecipes) ? favoriteRecipes : [];
    myFavoritesSection.innerHTML = recipes.length
      ? recipes.map(recipe => renderCard(recipe, 'favorite', '')).join('')
      : '<div class="popular-empty">\uC800\uC7A5\uD55C \uB808\uC2DC\uD53C\uAC00 \uC5EC\uAE30\uC5D0 \uD45C\uC2DC\uB3FC\uC694.</div>';
  };
  const originalSetTab = window.setTab;
  if (typeof originalSetTab === 'function') {
    window.setTab = function(tab, ...args) {
      const targetTab = tab === 'favorites' ? 'reco' : tab;
      const result = originalSetTab.call(this, targetTab, ...args);
      favoritesPage.classList.toggle('hidden', tab !== 'favorites');
      document.querySelector('.phone')?.classList.toggle('favorites-view', tab === 'favorites');
      if (tab === 'favorites') {
        document.getElementById('recommend-page')?.classList.add('hidden');
        document.getElementById('search-page')?.classList.add('hidden');
        document.getElementById('tab-reco')?.classList.remove('active');
        document.getElementById('tab-search')?.classList.remove('active');
        document.getElementById('nav-home')?.classList.remove('active');
        favoritesNav.classList.add('active');
      } else {
        favoritesNav.classList.remove('active');
      }
      return result;
    };
  }
  const homeNav = document.getElementById('nav-home');
  if (homeNav) homeNav.onclick = () => {
    window.setTab?.('reco');
    document.querySelector('.body')?.scrollTo({top:0, behavior:'smooth'});
  };
  favoritesNav.addEventListener('click', () => {
    window.setTab?.('favorites');
    document.querySelector('.body')?.scrollTo({top:0, behavior:'smooth'});
  });
  const syncFavoriteButtons = () => {
    document.querySelectorAll('.favorite-toggle[data-favorite-recipe-id]').forEach(button => {
      const active = favoriteIds.has(button.dataset.favoriteRecipeId);
      button.classList.toggle('is-favorite', active);
      button.setAttribute('aria-pressed', String(active));
      if (button.classList.contains('hero-favorite-heart')) {
        button.textContent = active ? '♥' : '♡';
        button.setAttribute('aria-label', active ? '즐겨찾기 해제' : '즐겨찾기');
        button.title = active ? '즐겨찾기 해제' : '즐겨찾기';
      } else {
        button.textContent = active ? '♥ 즐겨찾기 해제' : '♡ 즐겨찾기';
      }
    });
  };
  let pantrySaveTimer = null;
  const savePantrySoon = () => {
    clearTimeout(pantrySaveTimer);
    pantrySaveTimer = setTimeout(() => request('save_ingredients'), 250);
  };
  const originalAddIngredient = window.addIngredient;
  if (typeof originalAddIngredient === 'function') {
    window.addIngredient = function(...args) {
      const result = originalAddIngredient.apply(this, args);
      savePantrySoon();
      return result;
    };
  }
  const originalRemoveIngredient = window.removeIngredient;
  if (typeof originalRemoveIngredient === 'function') {
    window.removeIngredient = function(...args) {
      const result = originalRemoveIngredient.apply(this, args);
      savePantrySoon();
      return result;
    };
  }
  const visionWidget = document.createElement('section');
  visionWidget.className = 'vision-widget';
  visionWidget.innerHTML = `
    <button type="button" class="vision-upload-button">📷 장보기 사진으로 재료 추가(BETA)</button>
    <input class="vision-file-input" type="file" accept="image/jpeg,image/png,image/webp" hidden>
    <div class="vision-status" role="status" aria-live="polite"></div>
    <div class="vision-photo-card" hidden>
      <div class="vision-file-name"></div>
      <img class="vision-preview" alt="선택한 장보기 사진 미리보기">
    </div>
    <div class="vision-candidates"></div>`;
  const ingredientInputRow = document.getElementById('ingredient')?.closest('.inputrow');
  if (ingredientInputRow) ingredientInputRow.insertAdjacentElement('beforebegin', visionWidget);
  const visionFileInput = visionWidget.querySelector('.vision-file-input');
  const visionStatus = visionWidget.querySelector('.vision-status');
  const visionPhotoCard = visionWidget.querySelector('.vision-photo-card');
  const visionFileName = visionWidget.querySelector('.vision-file-name');
  const visionPreview = visionWidget.querySelector('.vision-preview');
  const visionCandidates = visionWidget.querySelector('.vision-candidates');
  let visionPreviewUrl = null;

  const defaultSeasonings = [
    '소금', '후추', '설탕', '식용유', '참기름', '간장',
    '국간장', '진간장', '식초', '고춧가루', '고추장', '된장', '맛술', '마늘',
  ];
  let customSeasonings = [];
  try {
    const savedSeasonings = JSON.parse(localStorage.getItem('what-to-eat-seasonings-v1') || '{}');
    selectedSeasonings = Array.isArray(savedSeasonings.selected) ? savedSeasonings.selected : [];
    customSeasonings = Array.isArray(savedSeasonings.custom) ? savedSeasonings.custom : [];
    assumeBasicPantry = typeof savedSeasonings.assumeBasicPantry === 'boolean'
      ? savedSeasonings.assumeBasicPantry
      : true;
  } catch (_) {}
  customSeasonings = [...new Set(customSeasonings.filter(name => typeof name === 'string' && name.trim()))];
  selectedSeasonings = [...new Set(selectedSeasonings.filter(name =>
    typeof name === 'string' && [...defaultSeasonings, ...customSeasonings].includes(name)
  ))];
  const seasoningWidget = document.createElement('section');
  seasoningWidget.className = 'seasoning-widget';
  if (ingredientChips) ingredientChips.insertAdjacentElement('beforebegin', seasoningWidget);
  const saveSeasonings = () => {
    try {
      localStorage.setItem('what-to-eat-seasonings-v1', JSON.stringify({
        selected: selectedSeasonings,
        custom: customSeasonings,
        assumeBasicPantry,
      }));
    } catch (_) {}
  };
  const renderSeasonings = () => {
    const options = [...new Set([...defaultSeasonings, ...customSeasonings])];
    const wasOpen = seasoningWidget.querySelector('.seasoning-details')?.open || false;
    seasoningWidget.innerHTML = `
      <details class="seasoning-details" ${wasOpen ? 'open' : ''}>
        <summary class="seasoning-heading">
          <strong>조미료</strong>
          <span class="seasoning-summary">
            <span class="seasoning-count">${selectedSeasonings.length}개 선택</span>
            <span class="seasoning-chevron" aria-hidden="true">
              <span class="seasoning-chevron-down"></span>
              <span class="seasoning-chevron-up"></span>
            </span>
          </span>
        </summary>
        <label class="seasoning-basic-pantry">
          <input type="checkbox" data-assume-basic ${assumeBasicPantry ? 'checked' : ''}>
          <span>물은 있다고 가정</span>
        </label>
        <div class="seasoning-options">${options.map(name => customSeasonings.includes(name)
        ? `<div class="seasoning-option">
            <label><input type="checkbox" data-seasoning="${escapeHtml(name)}" ${selectedSeasonings.includes(name) ? 'checked' : ''}>
              <span>${escapeHtml(name)}</span></label>
            <button type="button" class="seasoning-remove" data-remove-seasoning="${escapeHtml(name)}" aria-label="${escapeHtml(name)} 삭제">×</button>
          </div>`
        : `<label class="seasoning-option">
            <input type="checkbox" data-seasoning="${escapeHtml(name)}" ${selectedSeasonings.includes(name) ? 'checked' : ''}>
            <span>${escapeHtml(name)}</span>
          </label>`).join('')}</div>
        <div class="seasoning-custom-entry">
          <input type="text" class="seasoning-custom-input" maxlength="40" placeholder="목록에 없는 조미료">
          <button type="button" class="seasoning-add-button">추가</button>
        </div>
        <div class="seasoning-note">선택한 조미료는 주재료보다 낮은 비중으로 반영됩니다.</div>
      </details>`;
  };
  renderSeasonings();
  seasoningWidget.addEventListener('change', event => {
    const assumeCheckbox = event.target.closest('input[type="checkbox"][data-assume-basic]');
    if (assumeCheckbox) {
      assumeBasicPantry = assumeCheckbox.checked;
      saveSeasonings();
      return;
    }
    const checkbox = event.target.closest('input[type="checkbox"][data-seasoning]');
    if (!checkbox) return;
    const name = checkbox.dataset.seasoning;
    selectedSeasonings = checkbox.checked
      ? [...new Set([...selectedSeasonings, name])]
      : selectedSeasonings.filter(item => item !== name);
    seasoningWidget.querySelector('.seasoning-count').textContent = `${selectedSeasonings.length}개 선택`;
    saveSeasonings();
  });
  seasoningWidget.addEventListener('keydown', event => {
    if (event.key === 'Enter' && event.target.matches('.seasoning-custom-input')) {
      event.preventDefault();
      seasoningWidget.querySelector('.seasoning-add-button').click();
    }
  });
  seasoningWidget.addEventListener('click', event => {
    const removeButton = event.target.closest('[data-remove-seasoning]');
    if (removeButton) {
      const name = removeButton.dataset.removeSeasoning;
      customSeasonings = customSeasonings.filter(item => item !== name);
      selectedSeasonings = selectedSeasonings.filter(item => item !== name);
      saveSeasonings();
      renderSeasonings();
      return;
    }
    const addButton = event.target.closest('.seasoning-add-button');
    if (!addButton) return;
    const input = seasoningWidget.querySelector('.seasoning-custom-input');
    const name = input?.value.trim();
    if (!name) return;
    if (!defaultSeasonings.includes(name) && !customSeasonings.includes(name)) {
      customSeasonings.push(name);
    }
    selectedSeasonings = [...new Set([...selectedSeasonings, name])];
    saveSeasonings();
    renderSeasonings();
  });

  visionWidget.querySelector('.vision-upload-button').addEventListener('click', () => {
    visionFileInput.click();
  });
  const fileToDataUrl = blob => new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(String(reader.result || ''));
    reader.onerror = () => reject(new Error('사진을 읽지 못했습니다.'));
    reader.readAsDataURL(blob);
  });
  visionFileInput.addEventListener('change', async () => {
    const file = visionFileInput.files?.[0];
    if (!file) return;
    visionCandidates.innerHTML = '';
    if (visionPreviewUrl) URL.revokeObjectURL(visionPreviewUrl);
    visionPreviewUrl = null;
    visionPhotoCard.hidden = true;
    if (file.size > 12 * 1024 * 1024) {
      visionStatus.textContent = '사진은 12MB 이하로 선택해 주세요.';
      visionFileInput.value = '';
      return;
    }
    visionPreviewUrl = URL.createObjectURL(file);
    visionPreview.src = visionPreviewUrl;
    visionPhotoCard.hidden = false;
    visionFileName.textContent = file.name;
    visionStatus.textContent = '사진을 준비하고 있습니다…';

    let bitmap;
    try {
      bitmap = await createImageBitmap(file);
      if (bitmap.width * bitmap.height > 40000000) {
        throw new Error('사진 해상도가 너무 큽니다. 더 작은 사진을 선택해 주세요.');
      }
      const scale = Math.min(1, 1600 / Math.max(bitmap.width, bitmap.height));
      const canvas = document.createElement('canvas');
      canvas.width = Math.max(1, Math.round(bitmap.width * scale));
      canvas.height = Math.max(1, Math.round(bitmap.height * scale));
      canvas.getContext('2d').drawImage(bitmap, 0, 0, canvas.width, canvas.height);
      const compressed = await new Promise((resolve, reject) => canvas.toBlob(
        blob => blob ? resolve(blob) : reject(new Error('사진을 변환하지 못했습니다.')),
        'image/jpeg', 0.84,
      ));
      const dataUrl = await fileToDataUrl(compressed);
      visionStatus.textContent = 'Gemini가 사진 속 재료를 확인하고 있습니다…';
      request('vision', {
        image_data: dataUrl.split(',')[1],
        mime_type: 'image/jpeg',
      });
    } catch (error) {
      visionStatus.textContent = error?.message || '사진을 처리하지 못했습니다.';
    } finally {
      bitmap?.close();
      visionFileInput.value = '';
    }
  });

  const renderVisionReply = reply => {
    if (reply.error) {
      visionStatus.textContent = reply.error;
      return;
    }
    const candidates = Array.isArray(reply.ingredients) ? reply.ingredients : [];
    if (!candidates.length) {
      visionStatus.textContent = '재료 후보를 찾지 못했어요. 물건이 더 잘 보이게 찍어 다시 시도해 주세요.';
      return;
    }
    visionStatus.textContent = '재료 후보를 확인하고 필요하면 이름을 수정해 주세요.';
    visionCandidates.innerHTML = `
      <div class="vision-candidate-list">${candidates.map((name, index) => `
        <label class="vision-candidate">
          <input type="checkbox" checked data-vision-index="${index}">
          <input type="text" value="${escapeHtml(name)}" aria-label="인식 재료 수정">
        </label>`).join('')}</div>
      <button type="button" class="vision-confirm-button">선택한 재료 추가</button>`;
  };
  visionCandidates.addEventListener('click', event => {
    const addButton = event.target.closest('.vision-confirm-button');
    if (!addButton) return;
    const selected = [...visionCandidates.querySelectorAll('.vision-candidate')]
      .filter(row => row.querySelector('input[type="checkbox"]')?.checked)
      .map(row => row.querySelector('input[type="text"]')?.value.trim())
      .filter(Boolean);
    const ingredientInput = document.getElementById('ingredient');
    if (!ingredientInput || typeof window.addIngredient !== 'function') {
      visionStatus.textContent = '재료 입력란을 찾지 못했습니다.';
      return;
    }
    const newNames = selected.filter(name => !items.includes(name));
    newNames.forEach(name => {
      ingredientInput.value = name;
      window.addIngredient();
    });
    visionStatus.textContent = `${newNames.length}개 재료를 목록에 추가했습니다.`;
    visionCandidates.innerHTML = '';
  });

  window.showRecommendations = function() {
    if (!Array.isArray(items) || items.length === 0) {
      showMessage('results', '재료를 먼저 추가해 주세요.');
      return;
    }
    suggested = true;
    showMessage('results', '레시피를 찾고 있어요...');
    request('recommend');
  };
  document.getElementById('recommend-sort')?.addEventListener('change', () => {
    if (suggested) window.showRecommendations();
  });
  window.browseAllRecipes = function(page = 1) {
    const searchInput = document.getElementById('recipe-query');
    if (searchInput) searchInput.value = '';
    showMessage('search-results', '전체 레시피를 불러오는 중…');
    request('browse', {page});
  };
  const searchResultsElement = document.getElementById('search-results');
  if (searchResultsElement) {
    const browseButton = document.createElement('button');
    browseButton.type = 'button';
    browseButton.className = 'browse-all-recipes';
    browseButton.textContent = '전체 레시피 보기';
    searchResultsElement.insertAdjacentElement('beforebegin', browseButton);
  }
  window.searchRecipes = function() {
    const query = document.getElementById('recipe-query')?.value.trim() || '';
    if (!query) {
      showMessage('search-results', '검색어를 입력해 주세요.');
      return;
    }
    showMessage('search-results', '검색 중...');
    request('search', {query});
  };
  document.addEventListener('click', event => {
    const browseButton = event.target.closest('.browse-all-recipes');
    if (browseButton) {
      window.browseAllRecipes(1);
      return;
    }
    const browsePageButton = event.target.closest('[data-browse-page]');
    if (browsePageButton && !browsePageButton.disabled) {
      window.browseAllRecipes(Number(browsePageButton.dataset.browsePage));
      return;
    }
    const favoriteButton = event.target.closest('[data-favorite-recipe-id]');
    if (favoriteButton) {
      const recipeId = String(favoriteButton.dataset.favoriteRecipeId);
      const removingFromFavorites = myFavoritesSection.contains(favoriteButton)
        && favoriteIds.has(recipeId);
      favoriteButton.disabled = true;
      if (removingFromFavorites) {
        favoriteIds.delete(recipeId);
        favoriteRecipes = favoriteRecipes.filter(recipe => String(recipe.recipe_id) !== recipeId);
        renderMyFavorites();
      }
      request('toggle_favorite', {recipe_id:recipeId});
      return;
    }
    const heroRecipeTarget = event.target.closest('[data-open-hero-recipe]');
    if (heroRecipeTarget) {
      const recipeName = heroFavoriteContent.querySelector('.hero-promo-copy h2')?.textContent || '';
      openHeroRecipeModal(heroRecipeTarget.dataset.openHeroRecipe, recipeName);
      return;
    }
    const button = event.target.closest('.details[data-recipe-id]');
    if (!button) return;
    const panel = button.closest('.my-favorite-main')?.querySelector('.details-content[data-recipe-id]')
      || button.closest('.recipe-card-actions')?.nextElementSibling
      || button.nextElementSibling;
    if (!panel) return;
    if (panel.classList.contains('open')) {
      panel.classList.remove('open');
      button.textContent = '재료와 조리 순서 보기 +';
      return;
    }
    panel.classList.add('open');
    button.textContent = '재료와 조리 순서 접기 −';
    if (panel.dataset.loaded === 'yes') return;
    panel.textContent = '상세 정보를 불러오는 중...';
    const detailKey = `${Date.now()}-${Math.random().toString(36).slice(2)}`;
    panel.dataset.detailKey = detailKey;
    request('detail', {recipe_id:button.dataset.recipeId, detail_key:detailKey});
  });

  window.addEventListener('message', event => {
    const data = event.data;
    if (data?.type !== 'streamlit:render') return;
    const reply = data.args?.reply;
    if (reply && reply.nonce && reply.nonce !== lastReplyNonce) {
      lastReplyNonce = reply.nonce;
      if (reply.kind === 'recommend' || reply.kind === 'search') {
        renderList(reply);
      } else if (reply.kind === 'browse') {
        renderBrowseList(reply);
      } else if (reply.kind === 'user_state') {
        if (reply.error) {
          heroFavoriteContent.textContent = reply.error;
          return;
        }
        const savedIngredients = Array.isArray(reply.ingredients) ? reply.ingredients : [];
        const legacyDemoIngredients = ['\ub2ec\uac40', '\uc591\ud30c', '\ub450\ubd80'];
        const isLegacyDemoPantry = savedIngredients.length === legacyDemoIngredients.length
          && savedIngredients.every((name, index) => name === legacyDemoIngredients[index]);
        const restoredIngredients = isLegacyDemoPantry ? [] : savedIngredients;
        items.splice(0, items.length, ...restoredIngredients);
        if (isLegacyDemoPantry) request('save_ingredients', {ingredients:[]});
        if (typeof window.renderItems === 'function') window.renderItems();
        favoriteIds = new Set((reply.favorite_ids || []).map(String));
        favoriteRecipes = reply.favorite_recipes || [];
        sampleRecipes = reply.sample_recipes || [];
        topFavorites = reply.top_favorites || [];
        topFavoritesDate = reply.top_favorites_date || null;
        renderHeroCarousel();
        renderMyFavorites();
        syncFavoriteButtons();
      } else if (reply.kind === 'ingredients_saved') {
        if (reply.error) showMessage('results', reply.error, 'color:#b33131');
      } else if (reply.kind === 'favorite_toggled') {
        document.querySelectorAll('[data-favorite-recipe-id]').forEach(button => { button.disabled = false; });
        if (reply.error) {
          myFavoritesSection.insertAdjacentHTML('afterbegin',
            `<div class="empty" style="color:#b33131">${escapeHtml(reply.error)}</div>`);
          request('load_user_state');
          return;
        }
        favoriteIds = new Set((reply.favorite_ids || []).map(String));
        favoriteRecipes = reply.favorite_recipes || [];
        renderHeroCarousel();
        renderMyFavorites();
        syncFavoriteButtons();
      } else if (reply.kind === 'vision') {
        renderVisionReply(reply);
      } else if (reply.kind === 'detail') {
        if (heroRecipeDetailKey && reply.detail_key === heroRecipeDetailKey) {
          heroRecipeModalContent.innerHTML = reply.error
            ? `<div class="empty" style="color:#b33131">${escapeHtml(reply.error)}</div>`
            : renderDetail(reply.detail, true);
        } else {
          const panel = [...document.querySelectorAll('.details-content[data-recipe-id]')]
            .find(el => reply.detail_key
              ? el.dataset.detailKey === String(reply.detail_key)
              : el.dataset.recipeId === String(reply.recipe_id ?? ''));
          if (panel) {
          panel.innerHTML = reply.error
            ? `<div class="empty" style="color:#b33131">${escapeHtml(reply.error)}</div>`
            : renderDetail(reply.detail);
          panel.dataset.loaded = 'yes';
          }
        }
      }
    }
    scheduleComponentFrameHeight();
  });
  window.addEventListener('resize', scheduleComponentFrameHeight);
  if (window.ResizeObserver) {
    const frameHeightObserver = new ResizeObserver(scheduleComponentFrameHeight);
    frameHeightObserver.observe(document.documentElement);
    if (document.body) frameHeightObserver.observe(document.body);
  }
  if (window.MutationObserver && document.body) {
    new MutationObserver(scheduleComponentFrameHeight).observe(document.body, {
      childList:true, subtree:true, attributes:true
    });
  }
  send('streamlit:componentReady', {apiVersion:1});
  scheduleComponentFrameHeight();
  renderHeroCarousel();
  renderMyFavorites();
  setTimeout(() => request('load_user_state'), 0);
})();
</script>"""


def _component_page(source_html: str) -> Path:
    if "</head>" not in source_html or "</body>" not in source_html:
        raise ValueError("The supplied HTML must have closing head and body tags.")
    for mascot_path in (HERO_MASCOT_PATH, LEFT_MASCOT_PATH):
        if not mascot_path.is_file():
            raise FileNotFoundError(f"Mascot image not found: {mascot_path}")

    banner_style = """<style>
.hero img { width:min(240px,50vw) !important; right:-27px !important; bottom:-48px !important; }
.hero {height:182px !important; min-height:182px !important; max-height:182px !important; box-sizing:border-box !important;}
.hero.hero-show-favorite > .copy,
.hero.hero-show-favorite > img {display:none !important;}
.phone.favorites-view .hero, .phone.favorites-view .tabs {display:none !important;}
.sort-control {display:flex; justify-content:flex-end; align-items:center; gap:7px; margin:16px 0 16px; color:#777; font-size:12px;}
.sort-control select {max-width:175px; padding:7px 9px; border:1px solid #e6e4df; border-radius:9px; background:#fff; color:#333; font:inherit;}
.hero-favorite-content {display:none;}
.hero-favorite-content.hero-slide-from-right {animation:heroSlideFromRight .36s ease both;}
.hero-favorite-content.hero-slide-from-left {animation:heroSlideFromLeft .36s ease both;}
@keyframes heroSlideFromRight {from {transform:translateX(32px); opacity:.35;} to {transform:translateX(0); opacity:1;}}
@keyframes heroSlideFromLeft {from {transform:translateX(-32px); opacity:.35;} to {transform:translateX(0); opacity:1;}}
@media (prefers-reduced-motion:reduce) {
  .hero-favorite-content.hero-slide-from-right,.hero-favorite-content.hero-slide-from-left {animation-duration:.01ms;}
}
.hero.hero-show-favorite .hero-favorite-content {
  position:absolute; inset:0; z-index:3; display:flex; flex-direction:row-reverse;
  align-items:center; gap:13px; padding:32px 18px 15px 22px;
}
.hero-favorite-picture {
  display:grid; width:118px; height:118px; flex:0 0 118px; place-items:center;
  overflow:hidden; border-radius:14px; background:rgba(255,255,255,.62);
}
.hero.hero-show-favorite .hero-favorite-picture img {
  position:static !important; right:auto !important; bottom:auto !important;
  display:block; width:100% !important; height:100% !important; padding:7px;
  object-fit:contain; mix-blend-mode:normal !important;
}
.hero-favorite-copy {min-width:0; flex:1; padding-right:2px;}
.hero-favorite-eyebrow {display:block; margin-bottom:5px; color:#88795f; font-size:10px; font-weight:700;}
.hero-favorite-copy h2 {display:-webkit-box; overflow:hidden; margin:0; color:#26241f; font-size:17px; line-height:1.25; -webkit-box-orient:vertical; -webkit-line-clamp:2;}
.hero-favorite-copy p {margin:4px 0 0; color:#777166; font-size:11px;}
.hero-favorite-save {margin-top:6px !important; padding:4px 9px !important; font-size:10px !important;}
.hero-favorite-loading,.hero-favorite-image-empty {color:#766d5b; font-size:12px;}
.hero.hero-promo-test .hero-favorite-content {display:block; padding:0;}
.hero.hero-promo-test .hero-favorite-picture {
  position:absolute; inset:0; z-index:0; display:block; width:auto; height:auto; border-radius:inherit;
  background:#694124;
}
.hero.hero-promo-test .hero-favorite-picture img {
  position:absolute !important; inset:0 !important; width:100% !important; height:100% !important;
  padding:0 !important; object-fit:cover !important; object-position:center 48%;
}
.hero.hero-promo-test .hero-favorite-image-empty {display:grid; width:100%; height:100%; place-items:center; color:#fff;}
.hero-promo-test .hero-promo-shade {
  position:absolute; inset:0; z-index:1; background:linear-gradient(180deg,rgba(22,16,11,.08) 18%,rgba(22,16,11,.78) 100%);
}
.hero-promo-test .hero-promo-hit-area {
  position:absolute; inset:0; z-index:2; width:100%; height:100%; padding:0;
  border:0; border-radius:inherit; background:transparent; cursor:pointer;
}
.hero-promo-test .hero-favorite-heart {
  position:absolute; top:11px; right:12px; z-index:4; display:grid; width:36px; height:36px;
  place-items:center; padding:0; border:1px solid rgba(255,255,255,.75); border-radius:50%;
  background:rgba(255,255,255,.9); color:#777168; font-size:22px; line-height:1;
  box-shadow:0 2px 9px rgba(0,0,0,.16); cursor:pointer;
}
.hero-promo-test .hero-favorite-heart.is-favorite {color:#e34e54;}
.hero-promo-test .hero-favorite-heart:disabled {opacity:.65; cursor:wait;}
.hero-promo-test .hero-promo-copy {
  position:absolute; inset:auto 15px 13px; z-index:3; min-width:0; padding:0; color:#fff;
  pointer-events:none;
}
.hero-promo-test .hero-promo-badges {display:flex; gap:5px; margin-bottom:5px;}
.hero-promo-test .hero-promo-badges span {
  padding:3px 8px; border:1px solid rgba(255,255,255,.5); border-radius:999px;
  background:rgba(255,255,255,.18); color:#fff; font-size:9px; font-weight:750; backdrop-filter:blur(5px);
}
.hero.hero-promo-test .hero-promo-copy h2 {
  display:-webkit-box; overflow:hidden; color:#fff; font-size:24px; line-height:1.16;
  white-space:normal; text-overflow:ellipsis; text-shadow:0 1px 5px rgba(0,0,0,.35);
  -webkit-box-orient:vertical; -webkit-line-clamp:2;
}
.hero.hero-promo-test .hero-promo-copy p {margin:3px 0 0; color:rgba(255,255,255,.86); font-size:10px;}
.hero-promo-test .hero-favorite-save {display:none !important;}
.hero-recipe-modal[hidden] {display:none !important;}
.hero-recipe-modal {
  position:fixed; inset:0; z-index:9999; display:grid; place-items:center;
  padding:18px; background:rgba(23,21,18,.58); backdrop-filter:blur(3px); overscroll-behavior:contain;
}
.hero-recipe-dialog {
  display:flex; flex-direction:column; width:min(560px,100%); max-height:min(82vh,720px);
  overflow:hidden; overscroll-behavior:contain; border:1px solid #ece8e1; border-radius:18px; background:#fff;
  box-shadow:0 18px 60px rgba(0,0,0,.22);
}
.hero-recipe-modal-header {
  display:flex; flex:0 0 auto; align-items:center; justify-content:space-between; gap:12px;
  padding:15px 18px; border-bottom:1px solid #eee;
}
.hero-recipe-modal-header h2 {margin:0; color:#26241f; font-size:19px;}
.hero-recipe-modal-header button {
  display:grid; width:32px; height:32px; place-items:center; border:0; border-radius:50%;
  background:#f3f1ed; color:#48443d; font-size:23px; line-height:1; cursor:pointer;
}
.hero-recipe-modal-content {overflow:auto; overscroll-behavior:contain; padding:18px; color:#37342e; font-size:14px; line-height:1.65;}
.detail-recipe-photo {
  display:flex; width:100%; height:auto; min-height:120px; margin:0 0 18px;
  align-items:center; justify-content:center; overflow:hidden; border-radius:13px; background:#f3f1ed;
}
.detail-recipe-photo img {display:block; width:auto; max-width:100%; height:auto; max-height:260px; object-fit:contain; object-position:center;}
.nutrition-panel {margin-top:14px; padding:12px; border:1px solid #eee9e1; border-radius:12px; background:#faf9f6;}
.nutrition-panel > strong {display:block; margin-bottom:9px;}
.nutrition-grid {display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); gap:7px;}
.nutrition-item {display:flex; justify-content:space-between; gap:8px; padding:8px 9px; border-radius:8px; background:#fff; font-size:13px;}
.nutrition-item span, .nutrition-panel small {color:#77746e;}
.nutrition-item strong {color:#302e29; font-weight:700;}
.nutrition-panel small {display:block; margin-top:8px; font-size:11px;}
.hero-recipe-modal-content .recipe-step {display:grid; grid-template-columns:24px 1fr; gap:6px; margin-top:7px;}
.hero-recipe-modal-content .recipe-step-number {font-weight:750;}
.hero-carousel-controls {
  position:absolute; top:auto; right:10px; bottom:9px; z-index:5; display:flex; align-items:center; gap:2px;
  padding:2px 4px; border:1px solid rgba(255,255,255,.28); border-radius:999px;
  background:rgba(0,0,0,.48); color:#fff;
}
.hero-carousel-controls button {display:grid; width:25px; height:25px; place-items:center; border:0; border-radius:50%; background:transparent; color:inherit; font-size:21px; line-height:1; cursor:pointer;}
.hero-carousel-counter {
  position:static; min-width:27px; text-align:center; font-size:10px; font-weight:700;
}
.recipe-photo {
  position:relative; width:100%; height:220px; margin-top:10px; overflow:hidden;
  display:flex; align-items:center; justify-content:center;
  background:#f2f0ec; border-radius:10px;
}
.recipe-photo .photo-backdrop {
  position:absolute; inset:-12px; width:calc(100% + 24px); height:calc(100% + 24px);
  object-fit:cover; filter:blur(14px) brightness(.78); opacity:.8;
  display:none !important;
}
.recipe-photo .photo-main {
  position:relative; z-index:1; display:block; width:100%; height:100%;
  object-fit:contain; object-position:center;
}
/* Isolate scrolling content so recipe images cannot paint over dashboard controls. */
.body {position:relative; z-index:0; isolation:isolate;}
.bottom {position:sticky !important; bottom:0 !important; z-index:5; display:flex !important; background:#fff !important; opacity:1 !important; backdrop-filter:none !important; -webkit-backdrop-filter:none !important;}
.bottom .navbtn[hidden] {display:none !important;}
.bottom .navbtn svg {width:20px; height:20px; fill:none; stroke:currentColor; stroke-width:1.8; stroke-linecap:round; stroke-linejoin:round;}
.my-favorites {scroll-margin-bottom:90px; margin:16px 0; padding:0; border:0; border-radius:0; background:transparent;}
.vision-widget {margin:2px 0 5px;}
.vision-upload-button {
  padding:3px 0; border:0; background:transparent; color:#6d786e;
  font-size:12px; text-decoration:underline; cursor:pointer;
}
.vision-confirm-button {
  padding:8px 12px; border:1px solid #d9ded9; border-radius:10px;
  background:#f7faf7; color:#344238; font-size:13px; cursor:pointer;
}
.vision-status {margin-top:5px; color:#6b746d; font-size:12px;}
.vision-status:empty {display:none;}
.favorite-toggle {
  margin:9px 8px 3px 0; padding:7px 11px; border:1px solid #e4e1dc;
  border-radius:999px; background:#fff; color:#555; font-size:12px; cursor:pointer;
}
.recipe-card-actions {display:flex; align-items:flex-end; justify-content:space-between; gap:8px; margin-top:8px;}
.recipe-card-actions .details {margin:0; padding:0 0 7px;}
.recipe-card-actions .favorite-toggle {flex:none; margin:0;}
.favorite-toggle.is-favorite {border-color:#f0d9d7; background:#fff5f4; color:#c64d4d;}
.favorite-toggle:disabled {opacity:.6; cursor:wait;}
.recipe-step {display:grid; grid-template-columns:max-content minmax(0,1fr); column-gap:5px; margin:8px 0; line-height:1.7;}
.recipe-step-number {white-space:nowrap;}
.popular-heading {display:flex; align-items:center; justify-content:space-between; gap:10px; margin-bottom:8px;}
.popular-heading strong {font-size:15px;}
.popular-heading span {color:#89877f; font-size:11px;}
.popular-name {flex:1; overflow:hidden; text-overflow:ellipsis; white-space:nowrap;}
.popular-empty {padding:8px 0; color:#89877f; font-size:12px;}
.vision-photo-card {
  margin-top:7px; padding:8px; border:1px solid #e8e8e5;
  border-radius:10px; background:#fbfbf9;
}
.vision-file-name {overflow:hidden; margin-bottom:6px; color:#666; font-size:11px; text-overflow:ellipsis; white-space:nowrap;}
.vision-preview {
  display:block; width:100%; max-height:210px; border-radius:8px;
  background:#f1f1ee; object-fit:contain;
}
.vision-candidate-list {display:grid; gap:6px; margin:9px 0;}
.vision-candidate {display:flex; align-items:center; gap:8px;}
.vision-candidate input[type="text"] {
  flex:1; min-width:0; padding:7px 9px; border:1px solid #ddd;
  border-radius:8px; background:#fff; color:#333; font-size:14px;
}
.seasoning-widget {
  margin:8px 0; padding:0; border:1px solid #e8e8e5;
  border-radius:11px; background:#fbfbf9;
}
.seasoning-details {padding:0 11px;}
.seasoning-details[open] {padding-bottom:10px;}
.seasoning-heading {
  position:relative; display:flex; align-items:center; justify-content:space-between; gap:4px;
  margin:0 -11px; padding:9px 11px; cursor:pointer; list-style:none;
}
.seasoning-heading::-webkit-details-marker {display:none;}
.seasoning-heading strong {font-size:15px;}
.seasoning-summary {display:flex; align-items:center; margin-left:auto; padding-right:21px;}
.seasoning-heading .seasoning-count {color:#818781; font-size:12px;}
.seasoning-basic-pantry {display:flex; align-items:center; gap:8px; margin:0 0 9px; padding:8px 9px; border-radius:9px; background:#f5f5f2; color:#4e514b; font-size:12px; cursor:pointer;}
.seasoning-basic-pantry input {accent-color:#6eaf85;}
.seasoning-chevron {
  position:absolute; top:50%; right:11px; display:block; width:16px; height:16px;
  transform:translateY(-50%); color:#777;
}
.seasoning-chevron-down, .seasoning-chevron-up {
  position:absolute; left:50%; top:50%; width:7px; height:7px;
  border-right:1.7px solid currentColor; border-bottom:1.7px solid currentColor;
  border-radius:1px;
}
.seasoning-chevron-down {transform:translate(-50%,-50%) rotate(45deg);}
.seasoning-chevron-up {visibility:hidden; transform:translate(-50%,-50%) rotate(225deg);}
.seasoning-details[open] .seasoning-chevron-down {visibility:hidden;}
.seasoning-details[open] .seasoning-chevron-up {visibility:visible;}
.seasoning-note {color:#818781; font-size:11px;}
.seasoning-details[open] .seasoning-heading {margin-bottom:9px;}
.seasoning-options {display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); gap:7px;}
.seasoning-option {
  display:flex; min-width:0; align-items:center; gap:7px; padding:7px 8px;
  border:1px solid #e6e7e4; border-radius:9px; background:#fff; color:#3e433f;
  font-size:13px; cursor:pointer;
}
.seasoning-option input {accent-color:#6eaf85;}
.seasoning-option label {display:flex; flex:1; min-width:0; align-items:center; gap:7px; cursor:pointer;}
.seasoning-option span {flex:1; overflow:hidden; text-overflow:ellipsis; white-space:nowrap;}
.seasoning-remove {border:0; background:transparent; color:#888; font-size:16px; cursor:pointer;}
.seasoning-custom-entry {display:flex; gap:7px; margin-top:10px;}
.seasoning-custom-input {
  flex:1; min-width:0; padding:8px 10px; border:1px solid #ddd;
  border-radius:9px; background:#fff; color:#333; font-size:13px;
}
.seasoning-add-button {
  padding:7px 12px; border:0; border-radius:9px;
  background:#292929; color:#fff; font-size:13px; cursor:pointer;
}
.seasoning-note {margin-top:8px;}
.browse-all-recipes {
  margin:12px 0 4px; padding:9px 13px; border:1px solid #ddd;
  border-radius:10px; background:#fff; color:#333; font-size:14px; cursor:pointer;
}
.recipe-pages {
  display:flex; justify-content:center; align-items:center; gap:12px;
  padding:14px 0; color:#666; font-size:13px;
}
.recipe-pages button {
  padding:7px 12px; border:1px solid #ddd; border-radius:9px;
  background:#fff; color:#333; font-size:13px; cursor:pointer;
}
.recipe-pages button:disabled {opacity:.45; cursor:default;}
.scroll-top {
  position:fixed !important; right:20px !important; bottom:20px !important; z-index:9999 !important;
  width:46px; height:46px; border:0; border-radius:50%;
  background:#202020; color:#fff; box-shadow:0 3px 12px rgba(0,0,0,.2);
  font-size:22px; line-height:1; cursor:pointer;
  display:grid; place-items:center;
}
.scroll-top:focus-visible {outline:3px solid #79b98e; outline-offset:3px;}
.perf-toggle {
  position:fixed !important; right:20px !important; bottom:76px !important; z-index:9998 !important;
  padding:8px 12px; border:1px solid #ddd; border-radius:999px;
  background:#fff; color:#333; box-shadow:0 3px 12px rgba(0,0,0,.14);
  font-size:12px; cursor:pointer;
}
@media (min-width:731px) {
  .brand-illustration {transform:translate(-50%,calc(-50% + 10px)) scale(1.33) scaleX(-1) !important;}
  .brand .brand-catchphrase {transform:translateY(10px) !important;}
}
@media (max-width:730px) {
  .hero img { width:min(230px,60vw) !important; right:-27px !important; bottom:-54px !important; }
  .hero.hero-show-favorite .hero-favorite-content {gap:8px; padding:33px 12px 13px 17px;}
  .hero-favorite-picture {width:100px; height:100px; flex-basis:100px;}
  .hero-favorite-copy h2 {font-size:15px;}
  .hero-favorite-eyebrow {font-size:9px;}
}
/* Slightly enlarge dashboard typography while leaving the cream hero banner unchanged. */
.phone-head .wordmark {font-size:21px !important;}
.tabs .tab {font-size:16px !important;}
.section-label {font-size:21px !important;}
.section-note {font-size:14px !important;}
.inputrow input, .add {font-size:16px !important;}
.chip, .empty {font-size:14px !important;}
.filter-head span {font-size:21px !important;}
.filter-head {margin-top:21px !important; margin-bottom:10px !important;}
.filter {font-size:14px !important;}
.primary {font-size:16px !important;}
.results-head strong {font-size:19px !important;}
.results-head span, .meta {font-size:12px !important;}
.result h3 {font-size:18px !important;}
.percent {font-size:14px !important;}
.subline, .details, .details-content {font-size:14px !important;}
.hint {font-size:12px !important;}
.navbtn {font-size:12px !important;}
.scroll-top {
  right:16px !important; bottom:calc(74px + env(safe-area-inset-bottom)) !important;
  opacity:0; visibility:hidden; pointer-events:none; transform:translateY(6px);
  transition:opacity .18s ease, transform .18s ease, visibility .18s;
}
.scroll-top.is-visible {opacity:1; visibility:visible; pointer-events:auto; transform:none;}
@media (min-width:731px) {
  .desktop, .phone {height:calc(100dvh - 16px) !important;}
  .phone-head {display:none !important;}
  .brand-illustration {
    width:min(78%,410px) !important; margin:0 auto 18px !important;
    transform:scaleX(-1) !important; transform-origin:center;
    filter:url(#transparent-white) !important; mix-blend-mode:normal !important;
  }
  .brand-steps {
    display:grid; grid-template-columns:repeat(3,minmax(0,1fr)); gap:9px;
    margin:24px 0 0; padding:0; list-style:none;
  }
  .brand-steps li {padding:12px 13px; border:1px solid #e8e5dc; border-radius:13px; background:#fff;}
  .brand-steps li span {display:block; margin-bottom:5px; color:#a58e62; font-size:11px; font-weight:800;}
  .brand-steps li strong {font-size:13px; line-height:1.45;}
}
@media (max-width:730px) {
  html, body {height:100% !important; overflow:hidden !important;}
  .desktop {height:100dvh !important; min-height:0 !important; overflow:hidden !important;}
  .phone {height:100dvh !important; min-height:0 !important; overflow:hidden !important;}
  .phone-head {position:relative !important; flex:0 0 62px !important; height:62px !important;}
  .body {
    flex:1 1 auto !important; min-height:0 !important; overflow-x:hidden !important;
    overflow-y:auto !important; overscroll-behavior-y:contain;
    padding:19px 20px 28px !important;
  }
  .bottom {position:relative !important; inset:auto !important; flex:0 0 auto !important; margin-top:0 !important;}
  .inputrow input {font-size:15px !important;}
}
</style>"""
    page = source_html.replace("</head>", banner_style + "</head>", 1)
    hero_image_data = base64.b64encode(HERO_MASCOT_PATH.read_bytes()).decode("ascii")
    left_image_data = base64.b64encode(LEFT_MASCOT_PATH.read_bytes()).decode("ascii")
    hero_image_uri = f"data:image/png;base64,{hero_image_data}"
    left_image_uri = f"data:image/png;base64,{left_image_data}"
    recipe_thumbnail_map = _prepare_recipe_thumbnails()
    mascot_script = (
        "<script>"
        "document.querySelector('.hero img').src = "
        + json.dumps(hero_image_uri)
        + ";document.querySelector('.brand-illustration').src = "
        + json.dumps(left_image_uri)
        + ";</script>"
    )
    recipe_thumbnail_script = (
        "<script>window.recipeThumbnails = "
        + json.dumps(recipe_thumbnail_map)
        + ";</script>"
    )
    scroll_top_markup = (
        '<button class="scroll-top" type="button" aria-label="맨 위로 이동" '
        'title="맨 위로">↑</button>'
    )
    performance_toggle_markup = (
        '<button class="perf-toggle" type="button">성능 측정</button>'
    )
    scroll_top_script = """<script>
(() => {
  const button = document.querySelector('.scroll-top');
  if (!button) return;
  const recommendButton = document.querySelector('#recommend-page .primary');
  const updateVisibility = () => {
    const mobile = window.matchMedia('(max-width:730px)').matches;
    const scrollArea = document.querySelector(mobile ? '.body' : '.phone');
    const scrollTop = scrollArea?.scrollTop || 0;
    const navHeight = document.querySelector('.bottom')?.getBoundingClientRect().height || 0;
    const recommendIsHidden = recommendButton?.closest('.hidden');
    const recommendIsClear = !recommendButton || recommendIsHidden
      || recommendButton.getBoundingClientRect().bottom < window.innerHeight - navHeight - 58;
    button.classList.toggle('is-visible', scrollTop > 120 && recommendIsClear);
  };
  document.querySelector('.body')?.addEventListener('scroll', updateVisibility, {passive:true});
  document.querySelector('.phone')?.addEventListener('scroll', updateVisibility, {passive:true});
  window.addEventListener('resize', updateVisibility, {passive:true});
  updateVisibility();
  button.addEventListener('click', () => {
    const candidates = [
      ...document.querySelectorAll('.body, .phone, main, [data-scrollable="true"]'),
      document.scrollingElement,
      document.documentElement,
      document.body,
    ].filter(Boolean);
    const scrollAreas = new Set(candidates.filter(element =>
      element.scrollHeight > element.clientHeight + 1
    ));
    scrollAreas.forEach(element => { element.scrollTop = 0; });
    window.scrollTo(0, 0);
  });
})();
</script>"""
    performance_probe_script = """<script>
(() => {
  const report = {
    scrollFrames: 0, slowFrames: 0, worstFrameMs: 0,
    longTasks: [], longAnimationFrames: null, imageSamples: [], imageFailures: 0, topJumpMs: [],
  };
  let scrolling = false;
  let previousFrame = 0;
  let scrollIdleTimer;
  let panelRefreshTimer;

  const percentile = (values, percent) => {
    if (!values.length) return null;
    const sorted = [...values].sort((a, b) => a - b);
    return Math.round(sorted[Math.min(sorted.length - 1, Math.ceil(percent * sorted.length) - 1)]);
  };
  const summary = () => {
    const images = performance.getEntriesByType('resource')
      .filter(entry => entry.initiatorType === 'img');
    const recipeImageRows = new Map();
    report.imageSamples.forEach(sample => {
      recipeImageRows.set(`${sample.recipe}|${sample.url}`, sample);
    });
    [...document.querySelectorAll('.recipe-photo .photo-main')].forEach(image => {
      const url = image.currentSrc || image.src;
      const key = `${image.alt}|${url}`;
      if (!recipeImageRows.has(key)) {
        recipeImageRows.set(key, {
          recipe: image.alt,
          url,
          naturalWidth: image.naturalWidth || null,
          naturalHeight: image.naturalHeight || null,
          loadMs: null,
          decodeMs: null,
        });
      }
    });
    const perRecipeImages = [...recipeImageRows.values()].map(image => {
        const url = image.url;
        const resources = images.filter(entry => entry.name === url);
        return {
          recipe: image.recipe,
          naturalWidth: image.naturalWidth,
          naturalHeight: image.naturalHeight,
          resourceEntries: resources.length,
          loadMs: resources.length
            ? Math.round(Math.max(...resources.map(entry => entry.duration)))
            : image.loadMs,
          decodeMs: image.decodeMs,
          url,
        };
      })
      .sort((a, b) => (b.loadMs || 0) - (a.loadMs || 0));
    return {
      capturedAt: new Date().toISOString(),
      scroll: {
        sampledFrames: report.scrollFrames,
        framesOver50ms: report.slowFrames,
        worstFrameMs: Math.round(report.worstFrameMs),
      },
      imageResources: {
        count: images.length,
        totalTransferBytes: images.reduce((sum, entry) => sum + (entry.transferSize || 0), 0),
        medianLoadMs: percentile(images.map(entry => entry.duration), .5),
        p95LoadMs: percentile(images.map(entry => entry.duration), .95),
        observedLoadFailures: report.imageFailures,
        perRecipe: perRecipeImages,
      },
      mainThreadLongTasks: {
        count: report.longTasks.length,
        totalMs: Math.round(report.longTasks.reduce((sum, task) => sum + task.duration, 0)),
        worstMs: report.longTasks.length ? Math.round(Math.max(...report.longTasks.map(task => task.duration))) : 0,
        duringScrollCount: report.longTasks.filter(task => task.duringScroll).length,
        duringScrollMs: Math.round(report.longTasks
          .filter(task => task.duringScroll)
          .reduce((sum, task) => sum + task.duration, 0)),
      },
      longAnimationFrames: {
        supported: report.longAnimationFrames !== null,
        count: report.longAnimationFrames?.length ?? 0,
        frames: report.longAnimationFrames?.slice(-10) ?? [],
      },
      topButtonResponseMs: {
        samples: report.topJumpMs.length,
        median: percentile(report.topJumpMs, .5),
        p95: percentile(report.topJumpMs, .95),
      },
    };
  };
  const sampleFrame = timestamp => {
    if (!scrolling) return;
    if (previousFrame) {
      const gap = timestamp - previousFrame;
      report.scrollFrames += 1;
      if (gap > 50) report.slowFrames += 1;
      report.worstFrameMs = Math.max(report.worstFrameMs, gap);
    }
    previousFrame = timestamp;
    requestAnimationFrame(sampleFrame);
  };
  const onScroll = () => {
    if (!scrolling) {
      scrolling = true;
      previousFrame = 0;
      requestAnimationFrame(sampleFrame);
    }
    clearTimeout(scrollIdleTimer);
    scrollIdleTimer = setTimeout(() => { scrolling = false; }, 180);
  };
  document.addEventListener('scroll', onScroll, true);
  window.addEventListener('scroll', onScroll, {passive:true});

  if ('PerformanceObserver' in window) {
    try {
      new PerformanceObserver(list => {
        list.getEntries().forEach(entry => report.longTasks.push({
          duration: entry.duration,
          duringScroll: scrolling,
        }));
      }).observe({type:'longtask', buffered:true});
    } catch (_) {}
    try {
      report.longAnimationFrames = [];
      new PerformanceObserver(list => {
        list.getEntries().forEach(entry => report.longAnimationFrames.push({
          durationMs: Math.round(entry.duration),
          blockingMs: Math.round(entry.blockingDuration || 0),
          duringScroll: scrolling,
          scripts: (entry.scripts || []).map(script => ({
            function: script.sourceFunctionName || '',
            invoker: script.invoker || '',
            durationMs: Math.round(script.duration),
            forcedLayoutMs: Math.round(script.forcedStyleAndLayoutDuration || 0),
            source: (script.sourceURL || '').slice(-120),
          })),
        }));
      }).observe({type:'long-animation-frame', buffered:true});
    } catch (_) {
      report.longAnimationFrames = null;
    }
  }

  const watchedImages = new WeakSet();
  const watchImage = image => {
    if (watchedImages.has(image)) return;
    watchedImages.add(image);
    if (!image.classList.contains('photo-main') || !image.alt) return;
    const recordImage = loadMs => {
      const sample = {
        recipe: image.alt,
        url: image.currentSrc || image.src,
        naturalWidth: image.naturalWidth || null,
        naturalHeight: image.naturalHeight || null,
        loadMs: loadMs === null ? null : Math.round(loadMs),
        decodeMs: null,
      };
      report.imageSamples.push(sample);
      const decodeStarted = performance.now();
      image.decode().then(() => {
        sample.decodeMs = Math.round(performance.now() - decodeStarted);
        sample.naturalWidth = image.naturalWidth || null;
        sample.naturalHeight = image.naturalHeight || null;
      }).catch(() => {});
    };
    if (image.complete) {
      if (image.naturalWidth === 0 && image.src) report.imageFailures += 1;
      else recordImage(null);
      return;
    }
    const started = performance.now();
    image.addEventListener('load', () => recordImage(performance.now() - started), {once:true});
    image.addEventListener('error', () => { report.imageFailures += 1; }, {once:true});
  };
  document.querySelectorAll('img').forEach(watchImage);
  new MutationObserver(records => records.forEach(record => record.addedNodes.forEach(node => {
    if (node.nodeType !== 1) return;
    if (node.matches?.('img')) watchImage(node);
    node.querySelectorAll?.('img').forEach(watchImage);
  }))).observe(document.documentElement, {childList:true, subtree:true});

  const topButton = document.querySelector('.scroll-top');
  if (topButton) topButton.addEventListener('click', () => {
    const started = performance.now();
    const candidates = [
      ...document.querySelectorAll('.body, .phone, main'),
      document.scrollingElement, document.documentElement, document.body,
    ].filter(Boolean);
    const checkTop = () => {
      const atTop = candidates.every(element => element.scrollTop <= 1);
      if (atTop || performance.now() - started > 8000) {
        report.topJumpMs.push(performance.now() - started);
      } else {
        requestAnimationFrame(checkTop);
      }
    };
    requestAnimationFrame(checkTop);
  }, {capture:true});

  const panel = document.createElement('aside');
  panel.setAttribute('aria-label', '스크롤 성능 진단');
  panel.style.cssText = 'display:none;position:fixed;z-index:10000;right:12px;top:12px;width:min(340px,calc(100vw - 24px));max-height:70vh;overflow:auto;padding:14px;border:1px solid #ddd;border-radius:12px;background:#fff;color:#222;box-shadow:0 8px 30px #0003;font:12px/1.5 system-ui,sans-serif;';
  panel.innerHTML = '<b>성능 진단</b><pre style="white-space:pre-wrap;margin:8px 0"></pre><button type="button" style="padding:6px 10px">측정 결과 복사</button>';
  document.body.appendChild(panel);
  const refreshPanel = () => {
    panel.querySelector('pre').textContent = JSON.stringify(summary(), null, 2);
  };
  panel.querySelector('button').addEventListener('click', async () => {
    try {
      await navigator.clipboard.writeText(JSON.stringify(summary(), null, 2));
      panel.querySelector('button').textContent = '복사 완료';
    } catch (_) {
      panel.querySelector('pre').textContent = JSON.stringify(summary(), null, 2);
    }
  });
  const toggle = document.querySelector('.perf-toggle');
  if (toggle) toggle.addEventListener('click', () => {
    panel.style.display = panel.style.display === 'none' ? 'block' : 'none';
    refreshPanel();
    clearInterval(panelRefreshTimer);
    if (panel.style.display !== 'none') panelRefreshTimer = setInterval(refreshPanel, 500);
  });
})();
</script>"""
    diagnostics_markup = (
        performance_toggle_markup + performance_probe_script
        if SHOW_PERFORMANCE_TOOLS
        else ""
    )
    page = page.replace(
        "</body>",
        mascot_script + recipe_thumbnail_script + scroll_top_markup + scroll_top_script
        + diagnostics_markup
        + _bridge_script() + "</body>",
        1,
    )
    COMPONENT_DIR.mkdir(parents=True, exist_ok=True)
    index_path = COMPONENT_DIR / "index.html"
    index_path.write_text(page, encoding="utf-8")
    return index_path


def _json_safe(value):
    return json.loads(json.dumps(value, ensure_ascii=False, default=str))


def _run_backend(event: dict) -> dict:
    request_started = time.perf_counter()
    nonce = str(event.get("nonce", ""))
    kind = event.get("kind")
    category = event.get("category")
    if category in (None, "", "전체"):
        category = None

    try:
        if kind == "load_user_state":
            import importlib
            import services.user_data as user_data_service

            # Streamlit reruns this host while keeping service modules cached.
            # Reload so backend edits (including ranking image fallbacks) take effect.
            user_data_service = importlib.reload(user_data_service)

            state = user_data_service.load_user_state(
                event.get("client_id"), event.get("ingredients", [])
            )
            return _json_safe({"nonce": nonce, "kind": "user_state", **state})

        if kind == "save_ingredients":
            from services.user_data import save_user_ingredients

            ingredients = save_user_ingredients(
                event.get("client_id"), event.get("ingredients", [])
            )
            return _json_safe({
                "nonce": nonce,
                "kind": "ingredients_saved",
                "ingredients": ingredients,
            })

        if kind == "toggle_favorite":
            from services.user_data import toggle_favorite

            result = toggle_favorite(event.get("client_id"), event.get("recipe_id"))
            return _json_safe({"nonce": nonce, "kind": "favorite_toggled", **result})

        if kind == "recommend":
            import importlib
            import services.recommend as recommend_service

            # Streamlit may rerun this app without unloading imported service modules.
            recommend_service = importlib.reload(recommend_service)
            recommend_recipes = recommend_service.recommend_recipes

            ingredients = event.get("ingredients", [])
            if not isinstance(ingredients, list):
                raise ValueError("Ingredients must be a list.")
            seasonings = event.get("seasonings", [])
            if not isinstance(seasonings, list):
                raise ValueError("Seasonings must be a list.")
            assume_basic_pantry = event.get("assume_basic_pantry", True)
            if not isinstance(assume_basic_pantry, bool):
                raise ValueError("Basic pantry preference must be a boolean.")
            sort_by = event.get("sort_by", "match")
            if sort_by not in {"match", "fewest_missing"}:
                raise ValueError("Unsupported recipe sort order.")
            recipes = recommend_recipes(
                ingredients,
                limit=20,
                category=category,
                seasonings=seasonings,
                assume_basic_pantry=assume_basic_pantry,
                sort_by=sort_by,
            )
            return _json_safe({
                "nonce": nonce,
                "kind": kind,
                "categoryLabel": event.get("category", "전체"),
                "recipes": recipes,
            })

        if kind == "search":
            from services.recipe_search import search_recipes

            query = str(event.get("query", "")).strip()
            recipes = search_recipes(query, category=category, limit=30)
            return _json_safe({
                "nonce": nonce,
                "kind": kind,
                "recipes": recipes,
            })

        if kind == "browse":
            import importlib
            import services.recipe_search as recipe_search_service

            if not hasattr(recipe_search_service, "list_recipes"):
                recipe_search_service = importlib.reload(recipe_search_service)
            result = recipe_search_service.list_recipes(
                page=int(event.get("page", 1)), page_size=40
            )
            return _json_safe({"nonce": nonce, "kind": kind, **result})

        if kind == "vision":
            encoded_image = event.get("image_data")
            if not isinstance(encoded_image, str):
                raise ValueError("사진 데이터가 전달되지 않았습니다.")
            if len(encoded_image) > 16 * 1024 * 1024 + 16:
                raise ValueError("사진은 12MB 이하로 올려 주세요.")
            try:
                image_bytes = base64.b64decode(encoded_image, validate=True)
            except (ValueError, base64.binascii.Error) as exc:
                raise ValueError("사진 데이터를 읽지 못했습니다.") from exc

            from services.vision import recognize_ingredients

            ingredients = recognize_ingredients(
                image_bytes, str(event.get("mime_type", ""))
            )
            return _json_safe({
                "nonce": nonce,
                "kind": kind,
                "ingredients": ingredients,
            })

        if kind == "detail":
            from services.recipe_search import get_recipe_detail

            recipe_id = event.get("recipe_id")
            detail = get_recipe_detail(recipe_id)
            return _json_safe({
                "nonce": nonce,
                "kind": kind,
                "recipe_id": recipe_id,
                "detail_key": event.get("detail_key"),
                "detail": detail,
            })

        raise ValueError(f"Unsupported request type: {kind}")
    except Exception as exc:
        logging.getLogger(__name__).exception(
            "Backend request failed: kind=%s elapsed_ms=%.0f",
            kind,
            (time.perf_counter() - request_started) * 1000,
        )
        return {
            "nonce": nonce,
            "kind": {
                "load_user_state": "user_state",
                "save_ingredients": "ingredients_saved",
                "toggle_favorite": "favorite_toggled",
            }.get(kind, kind),
            "recipe_id": event.get("recipe_id"),
            "detail_key": event.get("detail_key"),
            "error": str(exc),
        }
    finally:
        logging.getLogger(__name__).info(
            "Backend request completed: kind=%s elapsed_ms=%.0f",
            kind,
            (time.perf_counter() - request_started) * 1000,
        )


st.set_page_config(
    page_title="뭐해먹고살지?",
    layout="wide",
    initial_sidebar_state="collapsed",
)

st.markdown(
    """<style>
html, body, #root, [data-testid="stAppViewContainer"],
[data-testid="stMain"], [data-testid="stMainBlockContainer"],
[data-testid="stVerticalBlock"] {
  width:100% !important; height:100dvh !important; max-height:100dvh !important;
  overflow:hidden !important; padding:0 !important; margin:0 !important;
}
header[data-testid="stHeader"], [data-testid="stToolbar"],
[data-testid="stDecoration"], footer {display:none !important;}
[data-testid="stMainBlockContainer"] {max-width:none !important;}
[data-testid="stElementContainer"]:has(iframe), [data-testid="stIFrame"] {
  width:100% !important; overflow:visible !important;
}
iframe {display:block !important; width:100% !important; border:0 !important;}
@media (max-width:730px) {
  html, body, #root, [data-testid="stAppViewContainer"],
  [data-testid="stMain"], [data-testid="stMainBlockContainer"],
  [data-testid="stVerticalBlock"] {
    height:auto !important; min-height:100dvh !important; max-height:none !important;
    overflow:visible !important;
  }
}
</style>""",
    unsafe_allow_html=True,
)

if not HTML_PATH.is_file():
    st.error(f"HTML file not found: {HTML_PATH}")
    st.stop()

try:
    source_html = HTML_PATH.read_text(encoding="utf-8-sig")
    component_index = _component_page(source_html)
except (OSError, UnicodeError, ValueError) as exc:
    st.error(f"Could not prepare the HTML component: {exc}")
    st.stop()

backend_component = components.declare_component(
    "what_to_eat_backend_bridge",
    path=str(component_index.parent),
)

if "backend_reply" not in st.session_state:
    st.session_state.backend_reply = None
if "backend_nonce" not in st.session_state:
    st.session_state.backend_nonce = None

# Clear the previous component event before recreating the widget. Image bytes
# arrive in that event and must not remain in Streamlit's session state.
if st.session_state.pop("clear_backend_component_event", False):
    st.session_state.pop("what_to_eat_backend_bridge", None)

event = backend_component(
    reply=st.session_state.backend_reply,
    default=None,
    key="what_to_eat_backend_bridge",
)

if isinstance(event, dict) and event.get("nonce") != st.session_state.backend_nonce:
    st.session_state.backend_nonce = event.get("nonce")
    st.session_state.backend_reply = _run_backend(event)
    st.session_state.clear_backend_component_event = True
    st.rerun()
