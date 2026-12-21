/* Congo Prime CMS — Dashboard JS */

// Auto-generate slug from title
function initSlugGenerator() {
  const titleInput = document.getElementById('id_title');
  const slugInput = document.getElementById('id_slug');
  const slugStatus = document.getElementById('slug-status');
  if (!titleInput || !slugInput) return;

  let userEditedSlug = slugInput.value.trim() !== '';

  titleInput.addEventListener('input', function() {
    if (!userEditedSlug) {
      slugInput.value = makeSlug(this.value);
      checkSlug();
    }
  });

  slugInput.addEventListener('input', function() {
    userEditedSlug = true;
    checkSlug();
  });

  function checkSlug() {
    const slug = slugInput.value.trim();
    if (!slug || !slugStatus) return;
    const pk = document.getElementById('article-pk') ? document.getElementById('article-pk').value : '';
    fetch(`/cms/articles/slug-check/?slug=${encodeURIComponent(slug)}&pk=${pk}`)
      .then(r => r.json())
      .then(data => {
        slugStatus.textContent = data.available ? '✓ Available' : '✗ Already taken';
        slugStatus.className = 'slug-status ' + (data.available ? 'ok' : 'taken');
      });
  }
}

function makeSlug(str) {
  return str.toLowerCase()
    .replace(/[^\w\s-]/g, '')
    .replace(/[\s_]+/g, '-')
    .replace(/^-+|-+$/g, '');
}

// Character counters
function initCharCounters() {
  document.querySelectorAll('[data-maxlength]').forEach(function(el) {
    const max = parseInt(el.dataset.maxlength);
    const counter = document.getElementById(el.id + '-counter');
    if (!counter) return;
    function update() {
      const len = el.value.length;
      counter.textContent = len + ' / ' + max;
      counter.className = 'char-counter' + (len > max ? ' danger' : len > max * 0.85 ? ' warning' : '');
    }
    el.addEventListener('input', update);
    update();
  });
}

// Quill rich text editor
function initQuillEditor() {
  const editorEl = document.getElementById('quill-editor-container');
  const hiddenTextarea = document.getElementById('id_content');
  if (!editorEl || !hiddenTextarea) return;

  if (typeof Quill === 'undefined') {
    initOfflineEditor(editorEl, hiddenTextarea);
    return;
  }

  const quill = new Quill('#quill-editor-container', {
    theme: 'snow',
    modules: {
      toolbar: [
        [{ 'header': [2, 3, 4, false] }],
        ['bold', 'italic', 'underline', 'strike'],
        [{ 'list': 'ordered' }, { 'list': 'bullet' }],
        ['blockquote', 'code-block'],
        ['link', 'image'],
        [{ 'align': [] }],
        ['clean']
      ]
    }
  });

  hiddenTextarea.style.display = 'none';
  hiddenTextarea.required = false;

  // Populate from textarea
  if (hiddenTextarea.value.trim()) {
    quill.root.innerHTML = hiddenTextarea.value;
  }

  let showingHTML = false;

  // On form submit, copy Quill HTML to textarea
  const form = document.getElementById('article-form');
  if (form) {
    form.addEventListener('submit', function() {
      if (!showingHTML) hiddenTextarea.value = quill.root.innerHTML;
      appendArticleSections(hiddenTextarea);
    });
  }

  // Toggle HTML source view
  const toggleBtn = document.getElementById('toggle-html-btn');
  if (toggleBtn) {
    toggleBtn.hidden = false;
    toggleBtn.addEventListener('click', function() {
      if (!showingHTML) {
        hiddenTextarea.value = quill.root.innerHTML;
        editorEl.style.display = 'none';
        hiddenTextarea.style.display = 'block';
        toggleBtn.textContent = 'Visual Editor';
        showingHTML = true;
      } else {
        quill.root.innerHTML = hiddenTextarea.value;
        hiddenTextarea.style.display = 'none';
        editorEl.style.display = 'block';
        toggleBtn.textContent = 'HTML Source';
        showingHTML = false;
      }
    });
  }
}

function initOfflineEditor(editorEl, textarea) {
  const toolbar = document.createElement('div');
  toolbar.className = 'flex gap-2';
  const editor = document.createElement('div');
  editor.className = 'form-control content-editor';
  editor.style.minHeight = '320px';
  editor.contentEditable = 'true';
  editor.setAttribute('role', 'textbox');
  editor.setAttribute('aria-label', 'Article content');
  editor.setAttribute('aria-multiline', 'true');
  editor.innerHTML = textarea.value;
  editorEl.append(toolbar, editor);

  for (const [label, command, value] of [
    ['Paragraph', 'formatBlock', 'p'],
    ['Heading 2', 'formatBlock', 'h2'],
    ['Heading 3', 'formatBlock', 'h3'],
    ['Bold', 'bold'],
    ['Italic', 'italic'],
    ['List', 'insertUnorderedList']
  ]) {
    const button = document.createElement('button');
    button.type = 'button';
    button.className = 'toggle-editor-btn';
    button.textContent = label;
    button.addEventListener('mousedown', event => event.preventDefault());
    button.addEventListener('click', () => {
      editor.focus();
      document.execCommand(command, false, value);
    });
    toolbar.append(button);
  }

  textarea.hidden = true;
  textarea.required = false;
  const toggle = document.getElementById('toggle-html-btn');
  toggle.hidden = false;
  toggle.addEventListener('click', () => {
    if (textarea.hidden) textarea.value = editor.innerHTML;
    else editor.innerHTML = textarea.value;
    textarea.hidden = !textarea.hidden;
    editorEl.hidden = !textarea.hidden;
    toggle.textContent = textarea.hidden ? 'HTML Source' : 'Visual Editor';
  });
  document.getElementById('article-form').addEventListener('submit', () => {
    if (textarea.hidden) textarea.value = editor.innerHTML;
    appendArticleSections(textarea);
  });
}

function initSectionFields() {
  const textarea = document.getElementById('id_content');
  const container = document.getElementById('article-sections-container');
  const template = document.getElementById('article-section-template');
  const addButton = document.getElementById('add-article-section');
  if (!textarea || !container || !template || !addButton) return;

  function bindSection(item) {
    item.querySelector('.article-section-remove').addEventListener('click', function() {
      if (container.children.length === 1) {
        item.querySelector('.article-section-title').value = '';
        item.querySelector('.article-section-copy').value = '';
      } else {
        item.remove();
      }
      renumberSections();
    });
  }

  function addSection(titleValue, copyValue) {
    const item = template.content.firstElementChild.cloneNode(true);
    item.querySelector('.article-section-title').value = titleValue || '';
    item.querySelector('.article-section-copy').value = copyValue || '';
    bindSection(item);
    container.appendChild(item);
    renumberSections();
  }

  function renumberSections() {
    Array.from(container.children).forEach(function(item, index) {
      item.querySelector('.article-section-number').textContent = 'Section ' + (index + 1);
    });
  }

  const savedContent = new DOMParser().parseFromString(textarea.value || '', 'text/html');
  const savedSections = Array.from(savedContent.querySelectorAll('[data-cms-section="true"]'));
  if (savedSections.length) container.replaceChildren();
  savedSections.forEach(function(section) {
    const heading = section.querySelector('h1,h2,h3,h4,h5,h6');
    const copy = Array.from(section.querySelectorAll('p')).map(function(paragraph) {
      const clone = paragraph.cloneNode(true);
      clone.querySelectorAll('br').forEach(function(lineBreak) { lineBreak.replaceWith('\n'); });
      return clone.textContent.trim();
    }).filter(Boolean).join('\n\n');
    addSection(heading ? heading.textContent.trim() : '', copy);
    section.remove();
  });
  textarea.value = savedContent.body.innerHTML;
  if (!container.children.length) addSection('', '');
  else {
    Array.from(container.children).forEach(bindSection);
    renumberSections();
  }

  addButton.addEventListener('click', function() {
    addSection('', '');
    container.lastElementChild.querySelector('.article-section-title').focus();
  });
}

function appendArticleSections(textarea) {
  const container = document.getElementById('article-sections-container');
  if (!textarea || !container) return;

  const sections = [];
  Array.from(container.children).forEach(function(item) {
    const heading = item.querySelector('.article-section-title').value.trim();
    const copy = item.querySelector('.article-section-copy').value.trim();
    if (!heading && !copy) return;

    const section = document.createElement('section');
    section.className = 'cms-article-section';
    section.setAttribute('data-cms-section', 'true');
    if (heading) {
      const headingElement = document.createElement('h3');
      headingElement.textContent = heading;
      section.appendChild(headingElement);
    }
    if (copy) {
      const paragraph = document.createElement('p');
      const safeCopy = copy.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
      paragraph.innerHTML = safeCopy.replace(/\r?\n/g, '<br>');
      section.appendChild(paragraph);
    }
    sections.push(section.outerHTML);
  });

  let baseContent = textarea.value.trim();
  if (/^(?:<p>\s*(?:<br\s*\/?>|&nbsp;|\s)*<\/p>\s*)+$/i.test(baseContent)) baseContent = '';
  textarea.value = [baseContent, ...sections].filter(Boolean).join('\n');
}

function initListingPreview() {
  const title = document.getElementById('id_title');
  const slug = document.getElementById('id_slug');
  const excerpt = document.getElementById('id_excerpt');
  const imageSelect = document.getElementById('id_featured_image');
  const authorSelect = document.getElementById('id_author');
  const publishedAt = document.getElementById('id_published_at');
  const card = document.querySelector('.listing-preview-card');
  if (!card) return;

  const titlePreview = document.getElementById('listing-preview-title');
  const excerptPreview = document.getElementById('listing-preview-excerpt');
  const urlPreview = document.getElementById('listing-preview-url');
  const imagePreview = document.getElementById('listing-preview-image');
  const datePreview = document.getElementById('listing-preview-date');
  const authorPreview = document.getElementById('listing-preview-author');
  const categoriesPreview = document.getElementById('listing-preview-categories');
  const openPreview = document.getElementById('listing-preview-open');
  const defaultImage = imagePreview ? (imagePreview.dataset.defaultSrc || imagePreview.src) : '';

  function update() {
    const articleTitle = title && title.value.trim() ? title.value.trim() : 'Your blog title';
    const articleSlug = slug && slug.value.trim() ? slug.value.trim().replace(/^\/+|\/+$/g, '') : 'your-article-slug';
    if (titlePreview) titlePreview.textContent = articleTitle;
    if (excerptPreview) excerptPreview.textContent = excerpt && excerpt.value.trim() ? excerpt.value.trim() : 'Your short summary will appear here on the blog listing page.';
    if (urlPreview) urlPreview.textContent = 'https://congoprime.com/blog/' + articleSlug + '/';

    if (imageSelect && imagePreview) {
      const selectedImage = imageSelect.options[imageSelect.selectedIndex];
      imagePreview.src = selectedImage && selectedImage.dataset.previewUrl ? selectedImage.dataset.previewUrl : defaultImage;
      const altInput = document.getElementById('id_featured_image_alt');
      imagePreview.alt = altInput && altInput.value.trim() ? altInput.value.trim() : articleTitle;
    }

    if (authorSelect && authorPreview) {
      const selectedAuthor = authorSelect.options[authorSelect.selectedIndex];
      authorPreview.textContent = selectedAuthor && selectedAuthor.value ? selectedAuthor.textContent.trim() : 'Congo Prime Editorial Team';
    }

    if (publishedAt && datePreview) {
      if (publishedAt.value) {
        const date = new Date(publishedAt.value);
        datePreview.textContent = Number.isNaN(date.getTime()) ? 'Publication date' : date.toLocaleDateString('en-GB', { day: '2-digit', month: 'short', year: 'numeric' });
      } else {
        datePreview.textContent = 'Date set on publish';
      }
    }

    if (categoriesPreview) {
      const selectedCategories = Array.from(document.querySelectorAll('input[name="categories"]:checked')).map(function(input) {
        const label = input.closest('label');
        return label ? label.textContent.trim() : '';
      }).filter(Boolean);
      categoriesPreview.replaceChildren();
      (selectedCategories.length ? selectedCategories : ['Category']).forEach(function(name) {
        const item = document.createElement('span');
        item.textContent = name;
        categoriesPreview.appendChild(item);
      });
    }

    if (openPreview && card.dataset.published === 'true') {
      openPreview.href = 'https://congoprime.com/blog/' + articleSlug + '/';
    }
  }

  [title, slug, excerpt, imageSelect, authorSelect, publishedAt, document.getElementById('id_featured_image_alt')]
    .filter(Boolean)
    .forEach(function(element) {
      element.addEventListener('input', update);
      element.addEventListener('change', update);
    });
  document.querySelectorAll('input[name="categories"]').forEach(function(input) {
    input.addEventListener('change', update);
  });
  update();
}

function initImageUploads() {
  const cardImage = document.getElementById('listing-preview-image');
  const urls = {};
  ['main', 'preview'].forEach(function(role) {
    const input = document.getElementById('id_' + role + '_upload');
    const image = document.getElementById(role === 'main' ? 'main-upload-preview' : 'card-upload-preview');
    if (!input || !image) return;
    input.addEventListener('change', function() {
      if (urls[role]) URL.revokeObjectURL(urls[role]);
      const file = input.files[0];
      image.hidden = !file;
      if (file) {
        urls[role] = URL.createObjectURL(file);
        image.src = urls[role];
        if (role === 'preview' && cardImage) cardImage.src = urls[role];
      } else if (role === 'preview' && cardImage) {
        const select = document.getElementById('id_featured_image');
        const option = select && select.options[select.selectedIndex];
        cardImage.src = option && option.dataset.previewUrl ? option.dataset.previewUrl : cardImage.dataset.defaultSrc;
      }
    });
  });
}

// Publish action buttons
function initPublishButtons() {
  document.querySelectorAll('[data-action]').forEach(function(btn) {
    btn.addEventListener('click', function() {
      const actionInput = document.getElementById('publish-action');
      if (actionInput) actionInput.value = this.dataset.action;
    });
  });
}

// Alert auto-dismiss
function initAlerts() {
  document.querySelectorAll('.alert[data-auto-dismiss]').forEach(function(el) {
    setTimeout(function() { el.style.opacity = '0'; setTimeout(function() { el.remove(); }, 400); }, 4000);
  });
}

// Confirm delete
function confirmDelete(msg) {
  return confirm(msg || 'Are you sure you want to delete this? This cannot be undone.');
}

// Mobile sidebar toggle
function initSidebarToggle() {
  const toggle = document.getElementById('sidebar-toggle');
  const sidebar = document.querySelector('.cms-sidebar');
  if (toggle && sidebar) {
    toggle.addEventListener('click', function() { sidebar.classList.toggle('open'); });
  }
}

// Init on DOM ready
document.addEventListener('DOMContentLoaded', function() {
  initImageUploads();
  initSlugGenerator();
  initCharCounters();
  initSectionFields();
  initQuillEditor();
  initListingPreview();
  initPublishButtons();
  initAlerts();
  initSidebarToggle();
});
