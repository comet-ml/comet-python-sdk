# Experiment logging methods

All are methods of the object `comet_ml.start()` returns. Signatures are in
`comet_ml/experiment.py` (class `CometExperiment`); read the docstring before
using an argument not shown here.

## Scalars and settings

| Method | Use for |
| --- | --- |
| `log_parameters(dict, prefix=None)` | Hyperparameters, once at start. Nested dicts are flattened. |
| `log_parameter(name, value)` | One hyperparameter |
| `log_metrics(dict, step=None, epoch=None, prefix=None)` | Several metrics at one step |
| `log_metric(name, value, step=None, epoch=None)` | One metric |
| `log_other(key, value)` / `log_others(dict)` | Metadata shown in the Other tab and usable in queries |
| `add_tag(tag)` / `add_tags([...])` | Labels to filter on |
| `set_name(name)` | Rename the run |
| `log_epoch_end(epoch_cnt, step=None)` | Mark an epoch done (progress bars) |

## Rich data

| Method | Use for |
| --- | --- |
| `log_confusion_matrix(y_true=, y_predicted=, labels=)` | Classification results; also accepts `matrix=` |
| `log_curve(name, x, y)` | A full curve at once (ROC, PR) |
| `log_figure(figure_name, figure)` | Matplotlib or Plotly figure |
| `log_image(image_data, name=, step=)` | Arrays, PIL images, file paths |
| `log_table(filename, tabular_data=, headers=)` | DataFrames, lists, CSV/TSV files |
| `log_text(text, step=, metadata=)` | Sample outputs, generations |
| `log_html(html)` | Custom HTML report in the HTML tab |
| `log_audio(audio_data, sample_rate=)` / `log_video(file)` | Media |
| `log_embedding(vectors, labels)` | Embedding projector |
| `log_histogram_3d(values, name=, step=)` | Weight or activation distributions |
| `log_dataframe_profile(dataframe, name=)` | Data profile of a DataFrame |

## Files, models, data

| Method | Use for |
| --- | --- |
| `log_asset(file_data, file_name=)` | Any file |
| `log_asset_data(data, name=)` | In-memory data (str, bytes, JSON-able) |
| `log_asset_folder(folder, recursive=)` | A directory of files |
| `log_remote_asset(uri)` | A file that stays in S3/GCS |
| `log_model(name, file_or_folder)` | Model weights, attached to the run |
| `log_remote_model(model_name, uri)` | Model stored elsewhere |
| `register_model(model_name, version=, stages=, tags=)` | Create a registry version from a logged model |
| `log_artifact(artifact)` / `get_artifact(name)` | Versioned datasets with lineage |
| `log_dataset_info(name=, version=, path=)` | Lightweight dataset reference |
| `log_dataset_hash(data)` | Fingerprint of the training data |
| `log_code(file_name=)` / `log_notebook(filename)` | Extra source files |

## Contexts

`with experiment.train():`, `with experiment.validate():`,
`with experiment.test():` and `with experiment.context_manager(name):` set a
context that is logged with each metric, so the same metric name splits into
`train_loss`, `validate_loss` and so on in the UI.

## Lifecycle

| Method | Use for |
| --- | --- |
| `get_key()` | The experiment key (32 characters) |
| `url` (property) | Link to the run in the UI |
| `end()` | Flush and close; always call it in scripts |
| `disable_mp()` | Turn off autologging patches for this run |
| `send_notification(title, status=)` | Email the user when the run ends |

## Documentation

- [Experiment reference (every log_* method)](https://www.comet.com/docs/v2/api-and-sdk/python-sdk/reference/Experiment/)
- [Log metrics and parameters](https://www.comet.com/docs/v2/guides/experiment-management/log-data/metrics-and-parameters/)
- [Log models](https://www.comet.com/docs/v2/guides/experiment-management/log-data/models/)
- [Log confusion matrices](https://www.comet.com/docs/v2/guides/experiment-management/log-data/confusion-matrix/)
- [Remote artifacts](https://www.comet.com/docs/v2/guides/artifacts/remote-artifacts/)
