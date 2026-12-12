// The WB panel provides its authenticated same-origin JSON request helper.
function wbScenarioEditor(request) {
  return scenarioEditor({
    list: () => request('scenarios'),
    change: data => request('scenarios', {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify(data)
    })
  });
}
