/* Browser-local persistence for the hosted demonstration. No shared server records. */
(() => {
  'use strict';
  function read(key) {
    try { const value = JSON.parse(localStorage.getItem(key) || '[]'); return Array.isArray(value) ? value : []; }
    catch { return []; }
  }
  function write(key, value) {
    try { localStorage.setItem(key, JSON.stringify(value)); }
    catch { throw new Error('Your browser could not save this record. Export the brief before leaving this page.'); }
  }
  window.ConsumerSimStorage = {
    studies: () => read('consumersim-studies'),
    study: id => read('consumersim-studies').find(x => x.study_id === id),
    saveStudy(study) { write('consumersim-studies', [study, ...read('consumersim-studies').filter(x => x.study_id !== study.study_id)].slice(0,30)); },
    notes: id => read('consumersim-notes').filter(x => x.study_id === id),
    saveNote(note) { write('consumersim-notes', [note, ...read('consumersim-notes')].slice(0,300)); },
    saveFeedback(feedback) { write('consumersim-feedback', [feedback, ...read('consumersim-feedback')].slice(0,100)); },
    feedback: () => read('consumersim-feedback'),
  };
})();
