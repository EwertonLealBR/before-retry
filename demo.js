'use strict';

// A single observation per example. The Python helper also reconciles batches.
function decide(action, evidence, scope, time) {
  if (scope !== 'same') return ['inspect', 'scope'];
  if (time === 'missing') return ['verify', 'missing'];
  if (evidence === 'receipt') return ['verify', 'receipt'];
  if (time === 'old') return ['verify', 'old'];
  if (evidence === 'present') return ['confirmed', action];
  if (evidence === 'pending') return ['pending', 'wait'];
  if (evidence === 'absent' && action === 'message') return ['review', 'failure'];
  return ['verify', 'absent'];
}

const cases = {
  pr: ['present', 'same', 'main', 'staging', 'c8', 'c7', 'PR #42'],
  post: ['receipt', 'same', 'team', 'public', 'v2', 'v1', 'post-3'],
  file: ['present', 'other', 'folder-1', 'folder-2', 'v3', 'v2', 'file-2'],
  job: ['pending', 'same', 'queue-A', 'queue-B', 'clip-1', 'clip-0', 'job-8'],
  message: ['absent', 'same', 'thread-1', 'thread-2', 'v1', 'v0', 'msg-7']
};

const words = {
  en: {
    headline: 'Did it go through?',
    intro: 'The connection dropped. Change the evidence to see what your agent should check before trying again.',
    scenario: 'Try an example', reset: 'Reset', lAction: 'Interrupted action', lEvidence: 'Evidence',
    lTarget: 'Scope', lAge: 'Timing', lPlan: 'Expected', lActual: 'Observed',
    searched: 'Searched', receiptScope: 'Receipt',
    privacy: 'Fictional data. This demo never contacts your accounts.',
    get: 'Get the skill', tag: 'An open-source skill for Codex and Claude Code',
    code: 'Read the Python helper', lang: 'Português', nav: 'Language and code',
    action: ['Open a pull request', 'Publish a post', 'Upload a file', 'Start a render', 'Send a message after a failure'],
    evidence: ['Found at destination', 'Submission receipt only', 'Still in progress', 'No match found'],
    target: ['Same details', 'Other target', 'Other version'],
    age: ['20 sec ago', '1 hour ago', 'Start unknown'],
    status: {confirmed: 'Confirmed', inspect: 'Mismatch', verify: 'Unconfirmed', pending: 'In progress', review: 'Review needed'},
    pr: ['Already open.', 'PR #42 matches the intended branch and commit. Keep that link and wait for review.'],
    post: ['Already published.', 'The right version is live in the intended channel. Save the link and skip the second post.'],
    file: ['Already there.', 'The destination folder contains this exact revision. No second upload is needed.'],
    job: ['Render complete.', 'The output for the intended job is available. Check the result before starting another job.'],
    message: ['Already sent.', 'The message appears in the intended thread despite the failure report. Skip the resend.'],
    wait: ['Follow this job.', 'The destination is still processing the request. Check this operation again before starting another.'],
    scope: ['Details differ.', 'Compare the intended destination and revision with the observation. Leave the other item untouched.'],
    receipt: ['Check the destination.', 'A receipt only confirms submission. Look up the operation before assuming it finished.'],
    missing: ['Rebuild the order.', 'The attempt time is missing. Establish whether this observation came after the attempt.'],
    old: ['Check again.', 'This observation is outside the 15-minute demo window. Get fresh evidence before deciding.'],
    failure: ['Review before retrying.', 'The attempt failed and a complete check found no match. Review authorization and duplicate protection first.'],
    absent: ['Keep checking.', 'A missing result after an uncertain submission may reflect a delay. Look up the original operation.']
  },
  pt: {
    headline: 'Será que chegou?',
    intro: 'A conexão caiu. Mude as evidências para ver o que o agente precisa conferir antes de tentar de novo.',
    scenario: 'Teste um exemplo', reset: 'Reiniciar', lAction: 'Ação interrompida', lEvidence: 'Evidência',
    lTarget: 'Comparação', lAge: 'Horário', lPlan: 'Esperado', lActual: 'Observado',
    searched: 'Consultado', receiptScope: 'Recibo',
    privacy: 'Os dados são fictícios. A demonstração não acessa suas contas.',
    get: 'Obter a skill', tag: 'Uma skill de código aberto para Codex e Claude Code',
    code: 'Ver o código Python', lang: 'English', nav: 'Idioma e código',
    action: ['Abrir um pedido de integração', 'Publicar um post', 'Enviar um arquivo', 'Iniciar uma renderização', 'Enviar mensagem após falha'],
    evidence: ['Item encontrado no destino', 'Só o recibo de envio', 'Ainda em andamento', 'Nenhum item encontrado'],
    target: ['Tudo igual', 'Outro destino', 'Outra versão'],
    age: ['Há 20 s', 'Há 1 hora', 'Início incerto'],
    status: {confirmed: 'Confirmado', inspect: 'Divergência', verify: 'Sem confirmação', pending: 'Em andamento', review: 'Revisão necessária'},
    pr: ['Pedido já aberto.', 'O PR #42 está na branch certa e tem o commit esperado. Guarde o link e aguarde a revisão.'],
    post: ['Já foi publicado.', 'A versão correta está no canal escolhido. Guarde o link e evite publicar de novo.'],
    file: ['Já está na pasta.', 'A pasta de destino contém a versão correta do arquivo. Não é preciso enviá-lo de novo.'],
    job: ['Render concluído.', 'O resultado da tarefa está disponível. Confira a saída antes de iniciar outra renderização.'],
    message: ['Mensagem enviada.', 'A mensagem aparece na conversa certa, apesar do aviso de falha. Não reenvie.'],
    wait: ['Acompanhe o pedido.', 'O destino ainda está processando a solicitação. Confira o andamento antes de iniciar outra.'],
    scope: ['Os dados diferem.', 'Compare destino e versão com o que foi solicitado. Preserve o outro item.'],
    receipt: ['Confira no destino.', 'O recibo só confirma o envio da solicitação. Consulte a operação para saber se ela terminou.'],
    missing: ['Confira a sequência.', 'Falta o horário da tentativa. Verifique se a consulta ocorreu depois do envio.'],
    old: ['Consulte de novo.', 'A consulta passou do limite de 15 minutos do exemplo. Busque uma evidência recente antes de decidir.'],
    failure: ['Revise antes de agir.', 'A tentativa falhou e uma consulta completa não encontrou o item. Confira a autorização e como evitar duplicações.'],
    absent: ['Continue verificando.', 'Pode haver atraso entre o envio e a exibição do item. Consulte a operação original.']
  }
};

function mount() {
  const el = id => document.getElementById(id);
  const choices = {
    action: Object.keys(cases), evidence: ['present', 'receipt', 'pending', 'absent'],
    target: ['same', 'other', 'version'], age: ['recent', 'old', 'missing']
  };
  let language = location.hash === '#pt' || (!location.hash && navigator.language.startsWith('pt')) ? 'pt' : 'en';

  function show() {
    const [a, e, target, age] = Object.keys(choices).map(key => el(key).value);
    const [status, reason] = decide(a, e, target, age);
    const [, , place, other, rev, previous, ref] = cases[a];
    const copy = words[language];
    const [headline, details] = copy[reason];
    el('decision').dataset.status = status;
    el('status').textContent = copy.status[status];
    el('verdict').textContent = headline;
    el('advice').textContent = details;
    el('scope').textContent = place + ' / ' + rev;
    el('lActual').textContent = e === 'absent' ? copy.searched : e === 'receipt' ? copy.receiptScope : copy.lActual;
    el('observed').textContent = (target === 'other' ? other : place) + ' / ' + (target === 'version' ? previous : rev);
    el('ref').textContent = e === 'absent' ? '' : e === 'receipt' ? 'ack-3' : ref;
  }

  function localize() {
    const copy = words[language];
    const pt = language === 'pt';
    document.documentElement.lang = pt ? 'pt-BR' : 'en';
    document.title = copy.headline + ' · Before Retry';
    el('lang').lang = pt ? 'en' : 'pt-BR';
    document.querySelector('nav').setAttribute('aria-label', copy.nav);
    el('install').href = 'https://github.com/EwertonLealBR/before-retry' +
      (pt ? '/blob/main/README.pt-BR.md#instale-em-um-projeto' : '#add-the-skill-to-one-project');
    for (const [key, value] of Object.entries(copy)) {
      if (typeof value === 'string' && el(key)) el(key).textContent = value;
    }
    for (const [key, values] of Object.entries(choices)) {
      const select = el(key);
      const selected = select.value || values[0];
      select.replaceChildren(...values.map((v, i) => new Option(copy[key][i], v)));
      select.value = selected;
    }
    show();
  }

  function preset() {
    const [evidence, target] = cases[el('action').value];
    el('evidence').value = evidence;
    el('target').value = target;
    el('age').value = 'recent';
    show();
  }
  el('controls').addEventListener('submit', e => e.preventDefault());
  el('controls').addEventListener('change', e => e.target.id === 'action' ? preset() : show());
  el('reset').addEventListener('click', () => { el('action').value = 'pr'; preset(); });
  el('lang').addEventListener('click', () => {
    language = language === 'en' ? 'pt' : 'en';
    history.replaceState(null, '', '#' + language);
    localize();
  });
  localize();
  el('lab').hidden = false;
}
if (typeof module !== 'undefined') module.exports = { decide, cases, words };
if (typeof document !== 'undefined') mount();
