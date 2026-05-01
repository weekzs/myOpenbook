from surreal_commands import CommandInput, CommandOutput, command

from open_notebook.video_notes.processor import (
    VideoNoteProcessor,
    VideoNoteTask,
    VideoNoteTaskOutput,
)


class VideoNoteProcessingInput(VideoNoteTask, CommandInput):
    pass


class VideoNoteProcessingOutput(VideoNoteTaskOutput, CommandOutput):
    pass


@command("process_video_note", app="open_notebook", retry={"max_attempts": 1})
async def process_video_note_command(
    input_data: VideoNoteProcessingInput,
) -> VideoNoteProcessingOutput:
    task_data = input_data.model_dump()
    if input_data.execution_context:
        task_data["command_id"] = str(input_data.execution_context.command_id)
    processor = VideoNoteProcessor(VideoNoteTask(**task_data))
    result = await processor.process()
    return VideoNoteProcessingOutput(**result.model_dump())
