// Small behaviours for the pages built from form_page.html (Category and Reminder forms). A
// field asks for one with a data- attribute that the form class sets, the way data-range-date
// works, so this file knows no form by name. Other fields are named by their form field name
// and looked up in the same <form>.
//
//   data-options-follow="type_field"   on a <select>: its options that carry a
//                                      data-category-type show only when it equals the value of
//                                      type_field, and a chosen option that gets hidden is cleared.
//   data-disables="field"              on a checkbox: ticked, it disables that field.
//   data-hide-rows="a b c"             on a <select>, with data-hide-rows-when="value": while the
//                                      select has that value, the rows (#field-a ...) are hidden.
//   data-unit-follows="field"          on an input, with data-unit-words='{"value": "word"}':
//                                      shows the word for the field's value beside the input.
(function () {
    function otherField(input, name) {
        return input.form && input.form.elements.namedItem(name);
    }

    // Runs `apply` now and whenever `source` changes.
    function follow(source, apply) {
        source.addEventListener('change', apply);
        apply();
    }

    document.querySelectorAll('select[data-options-follow]').forEach(function (select) {
        const typeField = otherField(select, select.dataset.optionsFollow);
        if (!typeField) return;
        follow(typeField, function () {
            Array.from(select.options).forEach(function (option) {
                const optionType = option.getAttribute('data-category-type');
                option.hidden = !!optionType && optionType !== typeField.value;
            });
            const current = select.options[select.selectedIndex];
            if (current && current.hidden) select.value = '';
        });
    });

    document.querySelectorAll('input[data-disables]').forEach(function (box) {
        const target = otherField(box, box.dataset.disables);
        if (!target) return;
        follow(box, function () { target.disabled = box.checked; });
    });

    document.querySelectorAll('select[data-hide-rows]').forEach(function (select) {
        const rows = select.dataset.hideRows.split(' ').map(function (name) {
            return document.getElementById('field-' + name);
        }).filter(Boolean);
        if (!rows.length) return;
        follow(select, function () {
            const hide = select.value === select.dataset.hideRowsWhen;
            rows.forEach(function (row) { row.hidden = hide; });
        });
    });

    document.querySelectorAll('input[data-unit-words]').forEach(function (input) {
        const source = otherField(input, input.dataset.unitFollows);
        if (!source) return;
        const words = JSON.parse(input.dataset.unitWords);
        const unit = document.createElement('span');
        unit.className = 'ms-2 text-muted';
        input.insertAdjacentElement('afterend', unit);
        follow(source, function () { unit.textContent = words[source.value] || ''; });
    });
})();
