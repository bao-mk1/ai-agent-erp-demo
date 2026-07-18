(() => {
  'use strict';

  const history = [];
  const colors = ['#2E5395', '#2E9599', '#ED7D31', '#548235', '#8E44AD', '#C0392B'];
  const messages = document.getElementById('chat-messages');
  const form = document.getElementById('chat-form');
  const input = document.getElementById('chat-input');
  const sendButton = document.getElementById('send-button');
  let chartIndex = 0;

  document.querySelectorAll('.tab').forEach((tab) => {
    tab.addEventListener('click', () => {
      document.querySelectorAll('.tab').forEach((item) => item.classList.remove('active'));
      document.querySelectorAll('.panel').forEach((panel) => panel.classList.remove('active'));
      tab.classList.add('active');
      document.getElementById(`section-${tab.dataset.tab}`).classList.add('active');
    });
  });

  function escapeHtml(value) {
    return String(value).replace(/[&<>'"]/g, (char) => ({
      '&': '&amp;', '<': '&lt;', '>': '&gt;', "'": '&#39;', '"': '&quot;'
    })[char]);
  }

  function scrollToBottom() {
    messages.scrollTop = messages.scrollHeight;
  }

  function addMessage(role, content, options = {}) {
    const row = document.createElement('div');
    row.className = `message-row ${role}`;
    const bubble = document.createElement('div');
    bubble.className = `bubble${options.error ? ' error' : ''}`;
    if (options.html) bubble.innerHTML = content;
    else bubble.innerHTML = escapeHtml(content);
    row.appendChild(bubble);
    messages.appendChild(row);
    scrollToBottom();
    return { row, bubble };
  }

  function addTyping() {
    return addMessage('bot', '<div class="typing"><span class="typing-label">Đang phân tích dữ liệu</span><span class="dot"></span><span class="dot"></span><span class="dot"></span></div>', { html: true }).row;
  }

  function renderTable(container, table) {
    const wrap = document.createElement('div');
    wrap.className = 'table-wrap';
    const el = document.createElement('table');
    el.className = 'data-table';
    const thead = document.createElement('thead');
    const headerRow = document.createElement('tr');
    (table.columns || []).forEach((column) => {
      const th = document.createElement('th');
      th.textContent = column;
      headerRow.appendChild(th);
    });
    thead.appendChild(headerRow);
    const tbody = document.createElement('tbody');
    (table.rows || []).forEach((row) => {
      const tr = document.createElement('tr');
      row.forEach((value) => {
        const td = document.createElement('td');
        td.textContent = typeof value === 'number' ? value.toLocaleString('vi-VN') : (value ?? '');
        tr.appendChild(td);
      });
      tbody.appendChild(tr);
    });
    el.append(thead, tbody);
    wrap.appendChild(el);
    container.appendChild(wrap);
  }

  function renderChart(container, chart) {
    const wrap = document.createElement('div');
    wrap.className = 'chart-wrap';
    const canvas = document.createElement('canvas');
    canvas.id = `chart_${Date.now()}_${chartIndex++}`;
    wrap.appendChild(canvas);
    container.appendChild(wrap);
    const isRound = chart.type === 'pie' || chart.type === 'doughnut';
    const datasets = (chart.datasets || []).map((dataset, index) => ({
      ...dataset,
      backgroundColor: isRound ? (chart.labels || []).map((_, i) => colors[i % colors.length]) : colors[index % colors.length],
      borderColor: isRound ? '#ffffff' : colors[index % colors.length],
      borderWidth: isRound ? 2 : 2,
      tension: chart.type === 'line' ? 0.28 : undefined
    }));
    new Chart(canvas.getContext('2d'), {
      type: chart.type,
      data: { labels: chart.labels || [], datasets },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: { title: { display: !!chart.title, text: chart.title } }
      }
    });
  }

  function renderSqlLog(container, log) {
    if (!log?.length) return;
    const details = document.createElement('details');
    details.className = 'sql-details';
    const summary = document.createElement('summary');
    summary.textContent = `🔍 Xem SQL đã chạy (${log.length})`;
    details.appendChild(summary);
    log.forEach((item) => {
      const pre = document.createElement('pre');
      pre.textContent = item.query || '';
      details.appendChild(pre);
      if (!item.ok && item.error) {
        const error = document.createElement('div');
        error.className = 'sql-error';
        error.textContent = `Lỗi: ${item.error}`;
        details.appendChild(error);
      }
    });
    container.appendChild(details);
  }

  async function sendMessage(text) {
    const content = text.trim();
    if (!content || sendButton.disabled) return;
    history.push({ role: 'user', content });
    addMessage('user', content);
    input.value = '';
    resizeInput();
    sendButton.disabled = true;
    const typing = addTyping();
    try {
      const response = await fetch('/api/chat', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ messages: history })
      });
      const data = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(data.detail || 'Máy chủ chưa thể xử lý yêu cầu.');
      typing.remove();
      const markdown = data.reply?.answer_markdown || '';
      const { bubble } = addMessage('bot', marked.parse(markdown), { html: true });
      if (data.reply?.table) renderTable(bubble, data.reply.table);
      if (data.reply?.chart) renderChart(bubble, data.reply.chart);
      renderSqlLog(bubble, data.sql_log);
      history.push({ role: 'assistant', content: markdown });
      scrollToBottom();
    } catch (error) {
      typing.remove();
      addMessage('bot', `Xin lỗi, chưa thể lấy dữ liệu lúc này. ${error.message}`, { error: true });
    } finally {
      sendButton.disabled = false;
      input.focus();
    }
  }

  function resizeInput() {
    input.style.height = 'auto';
    input.style.height = `${Math.min(input.scrollHeight, 120)}px`;
  }

  form.addEventListener('submit', (event) => {
    event.preventDefault();
    sendMessage(input.value);
  });
  input.addEventListener('input', resizeInput);
  input.addEventListener('keydown', (event) => {
    if (event.key === 'Enter' && !event.shiftKey) {
      event.preventDefault();
      form.requestSubmit();
    }
  });
  document.querySelectorAll('.chip').forEach((chip) => {
    chip.addEventListener('click', () => {
      input.value = chip.textContent.trim();
      resizeInput();
      sendMessage(input.value);
    });
  });

  addMessage('bot', marked.parse('Xin chào! Tôi là **Trợ lý số liệu CMC**, hỗ trợ Ban giám đốc tra cứu và phân tích dữ liệu bằng tiếng Việt.\n\nHiện tôi có dữ liệu **BRAVO bán hàng** và **báo cáo Phòng Thiết kế**. Anh/chị có thể chọn một câu hỏi gợi ý hoặc nhập câu hỏi bên dưới.'), { html: true });

  const uploadForm = document.getElementById('upload-form');
  const uploadButton = document.getElementById('upload-button');
  const uploadResult = document.getElementById('upload-result');
  uploadForm.addEventListener('submit', async (event) => {
    event.preventDefault();
    const file = document.getElementById('upload-file').files[0];
    if (!file) return;
    const formData = new FormData();
    formData.append('file', file);
    formData.append('phong_ban', document.getElementById('phong-ban').value);
    uploadButton.disabled = true;
    uploadButton.textContent = 'Đang xử lý…';
    uploadResult.className = '';
    uploadResult.innerHTML = '';
    try {
      const response = await fetch('/api/upload', { method: 'POST', body: formData });
      const data = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(data.detail || 'Không thể cập nhật dữ liệu.');
      const months = data.cac_thang || [];
      const monthsText = months.length ? `${Math.min(...months)}–${Math.max(...months)}/2026` : 'Không có';
      const uploadedAt = data.uploaded_at ? new Date(data.uploaded_at).toLocaleString('vi-VN') : '';
      uploadResult.className = 'upload-result success';
      uploadResult.innerHTML = `<h3>✅ Đã cập nhật data lake</h3>
        <table class="result-table"><tbody>
          <tr><td>Đầu việc checklist</td><td>${Number(data.tk_checklist || 0).toLocaleString('vi-VN')}</td></tr>
          <tr><td>Chi tiết theo người</td><td>${Number(data.tk_checklist_nguoi || 0).toLocaleString('vi-VN')}</td></tr>
          <tr><td>Bảng tổng hợp</td><td>${Number(data.tk_tong_hop || 0).toLocaleString('vi-VN')}</td></tr>
          <tr><td>Nhân sự</td><td>${Number(data.tk_nhan_su || 0).toLocaleString('vi-VN')}</td></tr>
        </tbody></table>
        <p class="result-meta">Các tháng: ${escapeHtml(monthsText)}${uploadedAt ? ` · Cập nhật lúc ${escapeHtml(uploadedAt)}` : ''}</p>`;
    } catch (error) {
      uploadResult.className = 'upload-result failure';
      uploadResult.innerHTML = `<h3>Không thể cập nhật dữ liệu</h3><div>${escapeHtml(error.message)}</div>`;
    } finally {
      uploadButton.disabled = false;
      uploadButton.textContent = 'Tải lên & cập nhật data lake';
    }
  });
})();
