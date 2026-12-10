from agents import FunctionTool, function_tool

from .directory_creator import DirectoryCreator
from .directory_deleter import DirectoryDeleter
from .directory_mover import DirectoryMover
from .file_creator import FileCreator
from .file_deleter import FileDeleter
from .file_differ import FileDiffer
from .file_directory_tree import FileDirectoryTree
from .file_editor import FileEditor
from .file_mover import FileMover
from .file_reader import FileReader
from .file_searcher import FileSearcher
from .path_finder import PathFinder
from .project_change_lister import ProjectChangeLister
from .project_path import ProjectPath
from .project_snapshot import project_snapshot

registered_tools: list[FunctionTool] = [
    function_tool(DirectoryCreator.create_directory),
    function_tool(DirectoryDeleter.delete_directory),
    function_tool(DirectoryMover.move_directory),
    function_tool(FileCreator.create_file),
    function_tool(FileDeleter.delete_file),
    function_tool(FileDiffer(project_snapshot).show_file_diff),
    function_tool(FileDirectoryTree.list_file_directory),
    function_tool(FileEditor.edit_file),
    function_tool(FileMover.move_file),
    function_tool(FileReader.read_file),
    function_tool(FileSearcher.search_files),
    function_tool(PathFinder.find_paths),
    function_tool(ProjectChangeLister(project_snapshot).list_project_changes),
    function_tool(ProjectPath.show_project_path),
]
