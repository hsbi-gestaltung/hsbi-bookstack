{{--
    Checklisten: makes task list boxes clickable on the normal page view.
    Rendered after pages.parts.page-display; returns nothing outside PageController@show.
    The server checks every permission again; this only decides which boxes are clickable.
--}}
@php
    $hsbiChk = null;
    if (isset($page) && $page instanceof \BookStack\Entities\Models\Page && empty($diff)
        && str_contains((string) $page->html, 'data-hsbi-chk-key')
        && hsbi_chk_enabled_for_request($page)) {
        $hsbiChkIsGuest = user()->isGuest();
        $hsbiChk = [
            'pageId'    => (int) $page->id,
            'canTick'   => hsbi_chk_user_can_tick(),
            'canUpdate' => !$hsbiChkIsGuest && userCan(\BookStack\Permissions\Permission::PageUpdate, $page),
            'userId'    => $hsbiChkIsGuest ? null : (int) user()->id,
            'url'       => url('/checkliste/' . $page->id . '/haken'),
            // Tickable keys come from the stored HTML (PageController@show replaced $page->html with the rendered one).
            // Items the render hook left without key (include mismatch) have no data-hsbi-chk-key, so JS never enables them.
            'keys'      => hsbi_chk_keys((string) $page->getRawOriginal('html')),
        ];
    }
@endphp
@if($hsbiChk && ($hsbiChk['canTick'] || $hsbiChk['canUpdate'] || $hsbiChk['userId'] !== null))
<script nonce="{{ $cspNonce ?? app(\BookStack\Util\CspService::class)->getNonce() }}">
(function () {
    var cfg = @json($hsbiChk);
    var root = document.currentScript.closest('[component="page-display"]') || document;
    var tokenMeta = document.querySelector('meta[name=token]');
    var token = tokenMeta ? tokenMeta.getAttribute('content') : '';
    var userId = cfg.userId === null ? null : String(cfg.userId);

    function notify(type, message) {
        if (window.$events && typeof window.$events[type] === 'function') {
            window.$events[type](message);
        } else {
            window.alert(message);
        }
    }

    function ownBox(li) {
        var inputs = li.querySelectorAll('input[type=checkbox]');
        for (var i = 0; i < inputs.length; i++) {
            if (inputs[i].closest('li') === li) return inputs[i];
        }
        return null;
    }

    // Same place as the server puts it: inside a <p> if there is one, before a nested list.
    function metaContainer(li) {
        for (var i = 0; i < li.children.length; i++) {
            if (li.children[i].tagName === 'P') return li.children[i];
        }
        return li;
    }

    function removeMeta(li) {
        li.querySelectorAll('.hsbi-chk-meta').forEach(function (span) {
            if (span.closest('li') !== li) return;
            var prev = span.previousSibling;
            if (prev && prev.nodeType === 3 && /\s$/.test(prev.data)) {
                prev.data = prev.data.slice(0, -1);
            }
            span.remove();
        });
    }

    function setMeta(li, text) {
        removeMeta(li);
        if (!text) return;
        var container = metaContainer(li);
        var nested = null;
        for (var i = 0; i < container.children.length; i++) {
            var tag = container.children[i].tagName;
            if (tag === 'UL' || tag === 'OL') { nested = container.children[i]; break; }
        }
        var span = document.createElement('span');
        span.className = 'hsbi-chk-meta';
        span.textContent = text; // names come from users: text only, never HTML
        container.insertBefore(document.createTextNode(' '), nested);
        container.insertBefore(span, nested);
    }

    function setTicked(li, tickUserId, meta) {
        var box = ownBox(li);
        if (tickUserId === null || tickUserId === undefined) {
            li.removeAttribute('data-hsbi-chk-user');
            if (box) box.checked = false;
            setMeta(li, null);
        } else {
            li.setAttribute('data-hsbi-chk-user', String(tickUserId));
            if (box) box.checked = true;
            setMeta(li, meta);
        }
        refresh(li);
    }

    // Clickable: open item if the person may tick it, ticked item if it is their own or they may edit the page.
    function refresh(li) {
        var box = ownBox(li);
        if (!box) return;
        var tickUser = li.getAttribute('data-hsbi-chk-user');
        var allowed = tickUser
            ? (cfg.canUpdate || (userId !== null && tickUser === userId))
            : (cfg.canTick && cfg.keys.indexOf(li.getAttribute('data-hsbi-chk-key')) !== -1);
        box.disabled = !allowed;
        li.classList.toggle('hsbi-chk-clickable', allowed);
        box.title = allowed ? (tickUser ? 'Haken entfernen' : 'Abhaken') : '';
    }

    function send(method, key) {
        return fetch(cfg.url, {
            method: method,
            credentials: 'same-origin',
            headers: {
                'X-CSRF-TOKEN': token,
                'X-Requested-With': 'XMLHttpRequest',
                'Accept': 'application/json',
                'Content-Type': 'application/x-www-form-urlencoded;charset=UTF-8'
            },
            // URLSearchParams, not FormData: PHP does not parse multipart bodies on DELETE.
            body: new URLSearchParams({ key: key }).toString()
        }).then(function (response) {
            return response.json().catch(function () { return {}; }).then(function (data) {
                return { status: response.status, data: data };
            });
        });
    }

    function failed(li, wasTicked) {
        var box = ownBox(li);
        if (box) box.checked = wasTicked;
        refresh(li);
        notify('error', 'Speichern nicht möglich. Bitte Seite neu laden.');
    }

    function onChange(li, box) {
        var key = li.getAttribute('data-hsbi-chk-key');
        var wasTicked = !!li.getAttribute('data-hsbi-chk-user');

        if (wasTicked && !window.confirm('Haken entfernen?')) {
            box.checked = true;
            return;
        }

        box.disabled = true;
        send(wasTicked ? 'DELETE' : 'POST', key).then(function (res) {
            if (!wasTicked && res.status === 200) {
                setTicked(li, res.data.user_id, res.data.meta);
            } else if (!wasTicked && res.status === 409 && res.data.meta) {
                setTicked(li, res.data.user_id, res.data.meta);
                notify('success', 'Schon abgehakt von ' + String(res.data.meta).replace(/^✓\s*/, ''));
            } else if (wasTicked && res.status === 200) {
                setTicked(li, null, null);
            } else {
                failed(li, wasTicked);
            }
        }, function () {
            failed(li, wasTicked);
        });
    }

    root.querySelectorAll('li.task-list-item[data-hsbi-chk-key]').forEach(function (li) {
        var box = ownBox(li);
        if (!box) return;
        refresh(li);
        box.addEventListener('change', function () { onChange(li, box); });
    });
})();
</script>
@endif
